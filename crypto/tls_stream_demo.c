/* TLS lab endpoints. The server/client modes preserve the three-message exercise. */
#include <arpa/inet.h>
#include <errno.h>
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>

#include <openssl/err.h>
#include <openssl/ssl.h>

static const char cipher[] = "TLS_AES_256_GCM_SHA384";
enum { LINE_SIZE = 1025 };

static void fail(const char *message)
{
    fprintf(stderr, "%s\n", message);
    ERR_print_errors_fp(stderr);
    exit(EXIT_FAILURE);
}

static int socket_timeout(int fd, int seconds)
{
    struct timeval timeout = {.tv_sec = seconds};
    return setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout)) == 0 &&
           setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof(timeout)) == 0;
}

static int local_socket(struct sockaddr_in address, int server)
{
    int fd = socket(AF_INET, SOCK_STREAM, 0);
    if (fd < 0)
        fail("Creazione socket fallita.");

    if (server) {
        if (bind(fd, (struct sockaddr *)&address, sizeof(address)) < 0 ||
            listen(fd, 1) < 0)
            fail("Impossibile ascoltare su 127.0.0.1.");

        socklen_t length = sizeof(address);
        if (getsockname(fd, (struct sockaddr *)&address, &length) < 0)
            fail("Impossibile leggere la porta locale.");
        printf("READY 127.0.0.1:%u\n", (unsigned)ntohs(address.sin_port));
        fflush(stdout);

        int listener = fd;
        fd = accept(listener, NULL, NULL);
        close(listener);
        if (fd < 0)
            fail("Accettazione TCP fallita.");
    } else if (connect(fd, (struct sockaddr *)&address, sizeof(address)) < 0) {
        fail("Collegamento TCP fallito.");
    }

    if (!socket_timeout(fd, 5))
        fail("Impossibile impostare i timeout del socket.");
    return fd;
}

/* TLS delivers bytes. Read up to the newline that ends our application message. */
static void expect_line(SSL *tls, const char *expected)
{
    for (size_t i = 0; expected[i] != '\0'; ++i) {
        char byte;
        if (SSL_read(tls, &byte, 1) != 1)
            fail("Risposta o messaggio incompleto sul canale TLS.");
        if (byte != expected[i])
            fail("Messaggio applicativo inatteso.");
    }
}

static void send_line(SSL *tls, const char *line)
{
    int length = (int)strlen(line);
    if (SSL_write(tls, line, length) != length)
        fail("Invio sul canale TLS fallito.");
}

static void exchange_messages(SSL *tls, int server)
{
    for (int seq = 1; seq <= 3; ++seq) {
        char message[16];
        char ack[16];
        snprintf(message, sizeof(message), "MSG %d\n", seq);
        snprintf(ack, sizeof(ack), "ACK %d\n", seq);

        if (server) {
            expect_line(tls, message);
            send_line(tls, ack);
        } else {
            send_line(tls, message);
            expect_line(tls, ack);
            printf("MSG %d -> ACK %d\n", seq, seq);
        }
    }
}

static SSL_CTX *make_context(int server, const char *group, const char *cert_or_ca,
                             const char *key)
{
    SSL_CTX *context = SSL_CTX_new(server ? TLS_server_method() : TLS_client_method());
    if (!context)
        return NULL;

    if (!SSL_CTX_set_min_proto_version(context, TLS1_3_VERSION) ||
        !SSL_CTX_set_max_proto_version(context, TLS1_3_VERSION) ||
        !SSL_CTX_set1_groups_list(context, group) ||
        !SSL_CTX_set_ciphersuites(context, cipher))
        goto failed;

    if (server) {
        if (!SSL_CTX_use_certificate_chain_file(context, cert_or_ca) ||
            !SSL_CTX_use_PrivateKey_file(context, key, SSL_FILETYPE_PEM) ||
            !SSL_CTX_check_private_key(context) ||
            !SSL_CTX_set_num_tickets(context, 0))
            goto failed;
    } else {
        if (!SSL_CTX_load_verify_locations(context, cert_or_ca, NULL))
            goto failed;
        SSL_CTX_set_verify(context, SSL_VERIFY_PEER, NULL);
    }
    return context;

failed:
    SSL_CTX_free(context);
    return NULL;
}

static SSL *make_session(SSL_CTX *context, int fd, const char *name)
{
    SSL *tls = SSL_new(context);
    if (tls && SSL_set_fd(tls, fd) &&
        (!name || (SSL_set1_host(tls, name) && SSL_set_tlsext_host_name(tls, name))))
        return tls;
    SSL_free(tls);
    return NULL;
}

static const char *check_handshake(SSL *tls, int server, const char *group)
{
    if ((server ? SSL_accept(tls) : SSL_connect(tls)) != 1) {
        if (!server && SSL_get_verify_result(tls) != X509_V_OK)
            return "certificate_verify_failed";
        return "handshake_failed";
    }

    const char *observed = SSL_get0_group_name(tls);
    if (!observed || strcasecmp(observed, group))
        return "unexpected_group";
    if (strcmp(SSL_get_version(tls), "TLSv1.3"))
        return "unexpected_tls_version";
    if (strcmp(SSL_get_cipher_name(tls), cipher))
        return "unexpected_ciphersuite";
    if (!server && (!SSL_get0_peer_certificate(tls) ||
                    SSL_get_verify_result(tls) != X509_V_OK))
        return "certificate_verify_failed";
    return NULL;
}

static int read_line(SSL *tls, char line[LINE_SIZE])
{
    for (int length = 0; length < LINE_SIZE - 1; ++length) {
        if (SSL_read(tls, &line[length], 1) != 1 || line[length] == '\0')
            return 0;
        if (line[length] == '\n') {
            line[length + 1] = '\0';
            return 1;
        }
    }
    return 0;
}

struct server_peer {
    SSL_CTX *context;
    const char *group;
    int fd;
};

static void *serve_peer(void *argument)
{
    struct server_peer peer = *(struct server_peer *)argument;
    free(argument);
    SSL *tls = make_session(peer.context, peer.fd, NULL);
    if (tls && socket_timeout(peer.fd, 60) && !check_handshake(tls, 1, peer.group)) {
        char line[LINE_SIZE];
        while (read_line(tls, line) && strncmp(line, "MSG ", 4) == 0) {
            /* Acknowledge the run, target, connection and sequence received over TLS. */
            memcpy(line, "ACK", 3);
            int length = (int)strlen(line);
            if (SSL_write(tls, line, length) != length)
                break;
        }
        SSL_shutdown(tls);
    }
    SSL_free(tls);
    close(peer.fd);
    return NULL;
}

static void serve_connections(SSL_CTX *context, const char *group, struct sockaddr_in address)
{
    int listener = socket(AF_INET, SOCK_STREAM, 0);
    int reuse = 1;
    if (listener < 0 ||
        setsockopt(listener, SOL_SOCKET, SO_REUSEADDR, &reuse, sizeof(reuse)) < 0 ||
        bind(listener, (struct sockaddr *)&address, sizeof(address)) < 0 ||
        listen(listener, 8) < 0)
        fail("Impossibile avviare il server TLS.");
    socklen_t address_length = sizeof(address);
    if (getsockname(listener, (struct sockaddr *)&address, &address_length) < 0)
        fail("Impossibile leggere la porta del server.");
    printf("READY %s:%u\n", inet_ntoa(address.sin_addr), (unsigned)ntohs(address.sin_port));
    fflush(stdout);

    pthread_attr_t attributes;
    if (pthread_attr_init(&attributes) != 0 ||
        pthread_attr_setdetachstate(&attributes, PTHREAD_CREATE_DETACHED) != 0)
        fail("Impossibile preparare i thread del server.");
    for (;;) {
        int fd = accept(listener, NULL, NULL);
        if (fd < 0) {
            if (errno == EINTR)
                continue;
            fail("Accettazione TCP fallita.");
        }
        struct server_peer *peer = malloc(sizeof(*peer));
        if (!peer) {
            close(fd);
            continue;
        }
        *peer = (struct server_peer){.context = context, .group = group, .fd = fd};
        pthread_t thread;
        if (pthread_create(&thread, &attributes, serve_peer, peer) != 0) {
            free(peer);
            close(fd);
        }
    }
}

static void worker_error(const char *code)
{
    printf("ERROR %s\n", code);
    fflush(stdout);
    exit(EXIT_FAILURE);
}

static void run_worker(SSL_CTX *context, const char *group, const char *name,
                       struct sockaddr_in address)
{
    int fd = socket(AF_INET, SOCK_STREAM, 0);
    if (fd < 0 || connect(fd, (struct sockaddr *)&address, sizeof(address)) != 0)
        worker_error("connection_failed");
    puts("TCP_CONNECTED");
    fflush(stdout);

    SSL *tls = make_session(context, fd, name);
    if (!tls)
        worker_error("configuration_error");
    const char *error = check_handshake(tls, 0, group);
    if (error)
        worker_error(error);
    printf("READY %s %s %s\n", SSL_get_version(tls), SSL_get0_group_name(tls),
           SSL_get_cipher_name(tls));
    fflush(stdout);

    char line[LINE_SIZE];
    while (fgets(line, sizeof(line), stdin)) {
        int length = (int)strlen(line);
        if (!length || line[length - 1] != '\n' || SSL_write(tls, line, length) != length ||
            !read_line(tls, line))
            worker_error("application_ack_failed");
        fputs(line, stdout);
        fflush(stdout);
    }

    SSL_shutdown(tls);
    SSL_free(tls);
    close(fd);
}

int main(int argc, char **argv)
{
    int worker = argc == 7 && strcmp(argv[1], "worker") == 0;
    int service = argc == 7 && strcmp(argv[1], "serve") == 0;
    if (!worker && !service &&
        (argc != 6 || (strcmp(argv[1], "server") && strcmp(argv[1], "client")))) {
        fprintf(stderr, "Uso: %s server GRUPPO PORTA CERTIFICATO CHIAVE\n"
                        "     %s client GRUPPO PORTA CA NOME_SERVER\n"
                        "     %s serve GRUPPO IP PORTA CERTIFICATO CHIAVE\n"
                        "     %s worker GRUPPO IP PORTA CA NOME_SERVER\n",
                argv[0], argv[0], argv[0], argv[0]);
        return EXIT_FAILURE;
    }

    int server = service || strcmp(argv[1], "server") == 0;
    const char *group = argv[2];
    int offset = worker || service;
    const char *port_arg = argv[3 + offset];
    char *end;
    errno = 0;
    long port = strtol(port_arg, &end, 10);
    if ((strcmp(group, "X25519") && strcmp(group, "X25519MLKEM768")) ||
        errno || *port_arg == '\0' || *end != '\0' || port < 0 || port > 65535 ||
        (!server && port == 0))
        fail("Usa X25519 o X25519MLKEM768 e una porta valida.");

    struct sockaddr_in address = {
        .sin_family = AF_INET,
        .sin_port = htons((unsigned short)port),
        .sin_addr = {.s_addr = htonl(INADDR_LOOPBACK)}
    };
    if (offset && inet_pton(AF_INET, argv[3], &address.sin_addr) != 1)
        fail("Indirizzo IPv4 non valido.");

    signal(SIGPIPE, SIG_IGN);
    const char *cert_or_ca = argv[4 + offset];
    const char *name_or_key = argv[5 + offset];
    SSL_CTX *context = make_context(server, group, cert_or_ca, name_or_key);
    if (!context) {
        if (worker)
            worker_error("configuration_error");
        fail("Configurazione TLS fallita.");
    }

    if (service)
        serve_connections(context, group, address);
    if (worker) {
        run_worker(context, group, name_or_key, address);
        SSL_CTX_free(context);
        return EXIT_SUCCESS;
    }

    int fd = local_socket(address, server);
    SSL *tls = make_session(context, fd, server ? NULL : name_or_key);
    if (!tls || check_handshake(tls, server, group))
        fail("Handshake TLS fallito.");

    printf("HANDSHAKE %s group=%s cipher=%s\n", SSL_get_version(tls),
           SSL_get0_group_name(tls), SSL_get_cipher_name(tls));
    if (!server)
        puts("Certificato del server verificato.");
    exchange_messages(tls, server);
    puts(server ? "OK: 3 ACK inviati su 1 connessione TLS."
                : "OK: 3 messaggi confermati su 1 connessione TLS.");

    SSL_shutdown(tls);
    SSL_free(tls);
    close(fd);
    SSL_CTX_free(context);
    return EXIT_SUCCESS;
}
