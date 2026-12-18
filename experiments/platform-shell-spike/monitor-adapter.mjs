import { createMonitorPanel } from "../playable-slice/monitor.mjs";

// Use the existing host-controlled PME lifecycle. The caller owns disposal.
export function attachMonitor(root, projection) {
  const find = id => root.querySelector("[data-monitor-" + id + "]");
  const status = find("status");
  const panel = createMonitorPanel({ panel: root, screen: find("screen"), values: find("values"),
    status, measurements: find("measurements"), rendererStatus: find("renderer-status") });
  let active = true;
  void panel.update(projection).then(() => {
    if (!active) return;
    if (root.dataset.monitorState === "ready") {
      const measurements = find("measurements");
      measurements.textContent = measurements.textContent.replace("Pulse source readings", "fixture target values");
    } else if (root.dataset.monitorState === "unavailable") {
      const message = "PME visualization unavailable. Fixed fixture values remain available.";
      find("measurements").textContent = message;
      find("renderer-status").textContent = message;
    }
  });
  const packet = projection.data.monitor;
  status.textContent = "Fixture preview time " + (packet.clinical_time_ms / 1000).toFixed(3) +
    " s · sample time " + (packet.source_time_ms / 1000).toFixed(3) + " s · no Pulse session.";
  return () => { active = false; panel.destroy(); };
}
