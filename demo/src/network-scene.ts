import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import type { Client, ClientState, NodeId, Profile, ReplayEvent } from "./replay";

const palette = {
  classic: 0x54d9d4, hybrid: 0xb0a2ff, blocked: 0xff8a91, control: 0xe7bd7e,
  alert: 0xf6a0df, inactive: 0x335369, pad: 0x22394b, casing: 0x53738b, edge: 0x82a8b7,
};

const locations: Record<NodeId, [number, number, number]> = {
  iot: [-4.3, 0, -0.75], drone: [-4.3, 0, 2.45], switch: [0, 0, 0.9],
  server: [4.1, 0, 0.9], qsno: [-1.25, 0, -3.2], ryu: [2.05, 0, -3.2], ids: [-4.8, 0, -3.65],
};

export const flatPositions: Record<NodeId, [number, number]> = {
  iot: [15, 44], drone: [15, 78], switch: [49, 61],
  server: [83, 61], qsno: [44, 18], ryu: [74, 18], ids: [13, 16],
};

type LinkTone = keyof typeof palette;
type Signal = { beads: THREE.Mesh[]; curve: THREE.Curve<THREE.Vector3>; start: number; reverse: boolean };
type Lane = { curve: THREE.Curve<THREE.Vector3>; mesh: THREE.Mesh<THREE.TubeGeometry, THREE.MeshBasicMaterial> };
type CameraMove = { from: THREE.Vector3; to: THREE.Vector3; at: number; zoom: number; fromZoom: number };
const laneSegments = 32;
const laneSides = 8;
const gatePosition = 0.36;

function box(group: THREE.Group, size: [number, number, number], at: [number, number, number],
             material: THREE.Material) {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(...size), material);
  mesh.position.set(...at);
  group.add(mesh);
  return mesh;
}

function ring(radius: number, inner: number, color: number) {
  const mesh = new THREE.Mesh(new THREE.RingGeometry(inner, radius, 48),
    new THREE.MeshBasicMaterial({ color, side: THREE.DoubleSide }));
  mesh.rotation.x = -Math.PI / 2;
  mesh.position.y = 0.076;
  return mesh;
}

function device(id: NodeId) {
  const group = new THREE.Group();
  const metal = new THREE.MeshStandardMaterial({ color: palette.casing, roughness: 0.36, metalness: 0.32 });
  const edge = new THREE.MeshStandardMaterial({ color: palette.edge, roughness: 0.4, metalness: 0.22 });
  const dark = new THREE.MeshStandardMaterial({ color: 0x162735, roughness: 0.5 });
  const lamp = new THREE.MeshBasicMaterial({ color: id === "qsno" || id === "ryu" ? palette.control : palette.classic });
  const pad = new THREE.Mesh(new THREE.CylinderGeometry(0.94, 1, 0.11, 48),
    new THREE.MeshStandardMaterial({ color: palette.pad, roughness: 0.38, metalness: 0.2 }));
  group.add(pad);
  pad.position.y = 0.015;
  group.add(ring(0.915, 0.885, 0x44647a));

  if (id === "iot") {
    box(group, [1.05, 0.13, 0.76], [0, 0.19, 0], metal);
    box(group, [0.48, 0.16, 0.38], [0, 0.31, 0.05], dark);
    for (const x of [-0.37, -0.19, 0, 0.19, 0.37]) box(group, [0.09, 0.045, 0.08], [x, 0.275, 0.31], lamp);
    box(group, [0.055, 0.48, 0.055], [-0.42, 0.49, -0.23], edge);
  } else if (id === "drone") {
    box(group, [0.62, 0.22, 0.48], [0, 0.50, 0], metal);
    box(group, [0.29, 0.15, 0.25], [0, 0.65, 0], dark);
    for (const x of [-0.57, 0.57]) {
      for (const z of [-0.46, 0.46]) {
        const arm = box(group, [0.68, 0.09, 0.08], [x / 2, 0.48, z / 2], edge);
        arm.rotation.y = -Math.atan2(z, x);
        const motor = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.12, 0.13, 16), dark);
        motor.position.set(x, 0.55, z);
        group.add(motor);
        box(group, [0.42, 0.025, 0.065], [x, 0.63, z], metal).rotation.y = Math.PI / 4;
      }
    }
    box(group, [0.14, 0.075, 0.035], [0, 0.52, 0.25], lamp);
  } else if (id === "ids") {
    const indicator = new THREE.MeshBasicMaterial({ color: palette.alert });
    box(group, [0.86, 0.42, 0.67], [0, 0.31, 0], dark);
    box(group, [0.86, 0.055, 0.67], [0, 0.55, 0], metal);
    box(group, [0.66, 0.055, 0.045], [0, 0.4, 0.34], indicator);
    box(group, [0.075, 0.30, 0.075], [-0.26, 0.65, -0.18], edge);
    group.add(ring(0.79, 0.76, palette.alert));
  } else if (id === "server") {
    box(group, [0.88, 1.48, 0.68], [0, 0.82, 0], metal);
    for (const y of [0.34, 0.76, 1.18]) {
      box(group, [0.78, 0.32, 0.05], [0, y, 0.35], dark);
      box(group, [0.08, 0.065, 0.022], [0.25, y, 0.39], lamp);
      box(group, [0.31, 0.028, 0.022], [-0.10, y, 0.39], edge);
    }
    box(group, [0.89, 0.065, 0.69], [0, 1.57, 0], edge);
  } else {
    const height = id === "switch" ? 0.32 : 0.46;
    box(group, [1.22, height, 0.66], [0, height / 2 + 0.1, 0], metal);
    box(group, [1.24, 0.065, 0.68], [0, height + 0.12, 0], edge);
    box(group, [1.10, 0.16, 0.035], [0, 0.25, 0.34], dark);
    for (const x of [-0.41, -0.25, -0.08, 0.08, 0.25, 0.41]) {
      box(group, [0.085, 0.045, 0.026], [x, 0.25, 0.36], lamp);
    }
  }
  group.position.set(...locations[id]);
  return group;
}

function location(id: NodeId, y = 0.12) {
  const [x, , z] = locations[id];
  return new THREE.Vector3(x, y, z);
}

function flowPath(ids: NodeId[]) {
  return new THREE.CatmullRomCurve3(ids.map(id => location(id, 0.23)), false, "centripetal");
}

function lane(client: Client, profile: Profile): Lane {
  const offset = (client === "iot" ? -0.20 : 0.20) + (profile === "HYBRID" ? 0.13 : -0.13);
  const nodes: NodeId[] = [client, "switch", "server"];
  const curve = new THREE.CatmullRomCurve3(
    nodes.map(id => location(id, 0.18).add(new THREE.Vector3(0, 0, offset))),
    false, "centripetal",
  );
  const mesh = new THREE.Mesh(new THREE.TubeGeometry(curve, laneSegments, 0.035, laneSides),
    new THREE.MeshBasicMaterial({ color: profile === "HYBRID" ? palette.hybrid : palette.classic,
      transparent: true, opacity: 0.72 }));
  mesh.visible = false;
  return { curve, mesh };
}

function pipe(from: NodeId, to: NodeId, diameter: number, color: number) {
  const geometry = new THREE.TubeGeometry(new THREE.LineCurve3(location(from), location(to)), 1, diameter, 8);
  return new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({ color }));
}

export function linkTone(client: ClientState): LinkTone {
  if (client.phase === "blocked"
      || (client.phase === "waiting" && client.ruleBlocksClassic && client.profile === "CLASSIC")) return "blocked";
  if (client.phase === "active") return client.profile === "HYBRID" ? "hybrid" : "classic";
  return "inactive";
}

export class NetworkScene {
  private readonly renderer: THREE.WebGLRenderer;
  private readonly scene = new THREE.Scene();
  private readonly camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 60);
  private readonly controls: OrbitControls;
  private readonly lanes = {
    iot: { CLASSIC: lane("iot", "CLASSIC"), HYBRID: lane("iot", "HYBRID") },
    drone: { CLASSIC: lane("drone", "CLASSIC"), HYBRID: lane("drone", "HYBRID") },
  };
  private readonly gates = {} as Record<Client, THREE.Group>;
  private readonly sensor = device("ids");
  private readonly sensorLinks = new THREE.Group();
  private readonly tap = location("iot", 0.19).lerp(location("switch", 0.19), 0.48);
  private readonly selection = ring(1.07, 0.995, palette.classic);
  private readonly packetGeometry = new THREE.SphereGeometry(0.105, 12, 10);
  private readonly materials = {
    classic: new THREE.MeshBasicMaterial({ color: palette.classic }),
    hybrid: new THREE.MeshBasicMaterial({ color: palette.hybrid }),
    control: new THREE.MeshBasicMaterial({ color: palette.control }),
    alert: new THREE.MeshBasicMaterial({ color: palette.alert }),
  };
  private readonly pulses: Signal[] = [];
  private readonly projected = new THREE.Vector3();
  private visible = true;
  private reduced = false;
  private width = 1;
  private height = 1;
  private cameraMove?: CameraMove;

  constructor(host: HTMLElement, private readonly labels: Record<NodeId, HTMLButtonElement>, lost: () => void) {
    const canvas = document.createElement("canvas");
    const context = canvas.getContext("webgl2", { antialias: true, alpha: true });
    if (!context) throw new Error("WebGL non disponibile");
    this.renderer = new THREE.WebGLRenderer({ canvas, context, antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.8));
    host.append(canvas);
    canvas.addEventListener("webglcontextlost", lost);
    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.enableDamping = true;
    this.controls.enablePan = false;
    this.controls.minZoom = 0.85;
    this.controls.maxZoom = 1.85;
    this.controls.maxPolarAngle = Math.PI / 2.25;
    this.controls.minPolarAngle = 0.23;
    this.reset();

    this.scene.add(new THREE.HemisphereLight(0xdbf8ff, 0x566a80, 2.3));
    const light = new THREE.DirectionalLight(0xc5eaff, 2.5);
    light.position.set(-5, 9, 3);
    this.scene.add(light);
    const ground = new THREE.GridHelper(16, 24, 0x476d7e, 0x365364);
    ground.material.transparent = true;
    ground.material.opacity = 0.28;
    ground.position.y = -0.045;
    this.scene.add(ground);
    for (const id of Object.keys(locations) as NodeId[]) if (id !== "ids") this.scene.add(device(id));
    this.scene.add(this.selection, this.sensor, this.sensorLinks);

    this.scene.add(pipe("iot", "switch", 0.041, palette.inactive), pipe("drone", "switch", 0.041, palette.inactive),
      pipe("switch", "server", 0.041, 0x58808f));
    for (const client of ["iot", "drone"] as const) {
      const { CLASSIC, HYBRID } = this.lanes[client];
      this.scene.add(CLASSIC.mesh, HYBRID.mesh);
      const gate = new THREE.Group();
      gate.position.copy(CLASSIC.curve.getPointAt(gatePosition));
      const tangent = CLASSIC.curve.getTangentAt(gatePosition);
      gate.rotation.y = Math.atan2(tangent.x, tangent.z);
      const frame = new THREE.MeshBasicMaterial({ color: palette.blocked });
      for (const x of [-0.22, 0.22]) box(gate, [0.048, 0.37, 0.06], [x, 0.11, 0], frame);
      box(gate, [0.47, 0.055, 0.07], [0, 0.27, 0], frame);
      box(gate, [0.41, 0.042, 0.047], [0, 0.12, 0], frame);
      gate.visible = false;
      this.gates[client] = gate;
      this.scene.add(gate);
    }
    for (const ids of [["qsno", "ryu"], ["ryu", "switch"]] as const) {
      const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(ids.map(id => location(id, 0.18))),
        new THREE.LineDashedMaterial({ color: 0xb28f63, dashSize: 0.19, gapSize: 0.13 }));
      line.computeLineDistances();
      this.scene.add(line);
    }
    for (const points of [[this.tap, location("ids", 0.19)], [location("ids", 0.19), location("qsno", 0.19)]]) {
      const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(points),
        new THREE.LineDashedMaterial({ color: 0xbd71a6, dashSize: 0.12, gapSize: 0.14, transparent: true, opacity: 0.7 }));
      line.computeLineDistances();
      this.sensorLinks.add(line);
    }
    this.setSensor(false);
    const resize = new ResizeObserver(() => {
      this.width = Math.max(host.clientWidth, 1);
      this.height = Math.max(host.clientHeight, 1);
      const aspect = this.width / this.height;
      const halfHeight = Math.max(3.55, 6.85 / aspect);
      this.camera.left = -halfHeight * aspect;
      this.camera.right = halfHeight * aspect;
      this.camera.top = halfHeight;
      this.camera.bottom = -halfHeight;
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(this.width, this.height, false);
    });
    resize.observe(host);
    this.renderer.setAnimationLoop(time => this.render(time));
  }

  reset() {
    this.cameraMove = undefined;
    const damping = this.controls.enableDamping;
    this.controls.enableDamping = false;
    this.controls.update();
    this.camera.position.set(1.6, 8.6, 11.6);
    this.camera.zoom = 1;
    this.controls.target.set(0, 0.15, -0.3);
    this.camera.updateProjectionMatrix();
    this.controls.update();
    this.controls.enableDamping = damping;
  }

  setVisible(visible: boolean) {
    this.visible = visible;
    if (!visible) {
      this.clearPulses();
      this.cameraMove = undefined;
    }
  }

  setReduced(reduced: boolean) {
    this.reduced = reduced;
    this.controls.enableDamping = !reduced;
    if (reduced) {
      this.clearPulses();
      this.cameraMove = undefined;
    }
  }

  setSensor(visible: boolean) {
    this.sensor.visible = visible;
    this.sensorLinks.visible = visible;
  }

  onManualCamera(callback: () => void) {
    this.controls.addEventListener("start", () => {
      this.cameraMove = undefined;
      callback();
    });
  }

  focus(nodes: NodeId[], zoom: number) {
    if (this.reduced || !this.visible || !nodes.length) return;
    const to = new THREE.Box3().setFromPoints(nodes.map(id => location(id))).getCenter(new THREE.Vector3());
    to.y = 0.15;
    this.cameraMove = { from: this.controls.target.clone(), to, at: performance.now(), zoom, fromZoom: this.camera.zoom };
  }

  setState(network: Record<Client, ClientState>, selected: NodeId) {
    this.selection.position.x = locations[selected][0];
    this.selection.position.z = locations[selected][2];
    for (const client of ["iot", "drone"] as const) {
      const state = network[client];
      this.gates[client].visible = state.ruleBlocksClassic;
      for (const profile of ["CLASSIC", "HYBRID"] as const) {
        const mesh = this.lanes[client][profile].mesh;
        const blocked = profile === "CLASSIC" && state.ruleBlocksClassic;
        mesh.visible = blocked || state.profile === profile || state.desired === profile;
        // The rejected lane ends at the gate. The hybrid lane can still reach the server.
        const segments = blocked ? Math.ceil(gatePosition * laneSegments) : laneSegments;
        mesh.geometry.setDrawRange(0, segments * laneSides * 6);
        mesh.material.color.setHex(palette[blocked ? "blocked" : profile === "HYBRID" ? "hybrid" : "classic"]);
        mesh.material.opacity = blocked ? 0.32 : state.phase === "active" && state.profile === profile ? 0.84 : 0.25;
      }
    }
  }

  indicate(event: ReplayEvent) {
    if (this.reduced || !this.visible) return;
    if (event.kind === "ack") {
      this.pulse(this.lanes[event.target_id][event.profile].curve, event.profile === "HYBRID" ? "hybrid" : "classic", true);
    } else if (event.kind === "rule_verified") {
      this.pulse(flowPath(["qsno", "ryu", "switch"]), "control");
    } else if (event.kind === "channel_opened") {
      this.pulse(this.lanes[event.target_id][event.profile].curve, event.profile === "HYBRID" ? "hybrid" : "classic");
    } else if (event.kind === "ids_alert") {
      this.pulse(new THREE.LineCurve3(this.tap, location("ids", 0.23)), "alert");
    } else if (event.kind === "input" && event.source === "suricata" && event.severity === "high") {
      this.pulse(flowPath(["ids", "qsno"]), "alert");
    } else if (event.kind === "input" && event.severity === "service_ready") {
      this.pulse(flowPath(["qsno", "ryu", "switch"]), "control");
    }
  }

  clearPulses() {
    for (const { beads } of this.pulses) this.scene.remove(...beads);
    this.pulses.length = 0;
  }

  private pulse(curve: THREE.Curve<THREE.Vector3>, tone: keyof NetworkScene["materials"], reverse = false) {
    if (this.pulses.length >= 16) this.scene.remove(...this.pulses.shift()!.beads);
    const beads = [1.12, 0.73, 0.47, 0.27].map(scale => {
      const mesh = new THREE.Mesh(this.packetGeometry, this.materials[tone]);
      mesh.scale.setScalar(scale);
      mesh.visible = false;
      return mesh;
    });
    this.scene.add(...beads);
    this.pulses.push({ beads, curve, start: performance.now(), reverse });
  }

  private render(time: number) {
    if (!this.visible) return;
    if (this.cameraMove) {
      const move = this.cameraMove;
      const fraction = Math.min(1, Math.max(0, (time - move.at) / 650));
      const eased = fraction * fraction * (3 - 2 * fraction);
      const before = this.controls.target;
      const offset = this.camera.position.clone().sub(before);
      before.lerpVectors(move.from, move.to, eased);
      this.camera.position.copy(before).add(offset);
      this.camera.zoom = THREE.MathUtils.lerp(move.fromZoom, move.zoom, eased);
      this.camera.updateProjectionMatrix();
      if (fraction === 1) this.cameraMove = undefined;
    }
    this.controls.update();
    for (let i = this.pulses.length - 1; i >= 0; i--) {
      const pulse = this.pulses[i];
      const fraction = Math.max(0, (time - pulse.start) / 760);
      if (fraction >= 1.18) {
        this.scene.remove(...pulse.beads);
        this.pulses.splice(i, 1);
      } else {
        pulse.beads.forEach((mesh, index) => {
          const progress = fraction - index * 0.06;
          mesh.visible = progress >= 0 && progress <= 1;
          if (mesh.visible) pulse.curve.getPointAt(pulse.reverse ? 1 - progress : progress, mesh.position);
        });
      }
    }
    this.renderer.render(this.scene, this.camera);
    for (const id of Object.keys(locations) as NodeId[]) {
      const [x, , z] = locations[id];
      const point = this.projected.set(x, 0.18, z + 1.03).project(this.camera);
      const left = Math.max(7, Math.min(93, (point.x + 1) * 50));
      const top = Math.max(7, Math.min(93, (1 - point.y) * 50));
      this.labels[id].style.left = left + "%";
      this.labels[id].style.top = top + "%";
    }
  }
}
