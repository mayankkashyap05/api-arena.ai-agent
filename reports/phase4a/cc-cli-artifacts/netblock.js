// Preload: refuse every non-loopback TCP connect (defence in depth for the CLI run).
const net = require("net");
const orig = net.Socket.prototype.connect;
net.Socket.prototype.connect = function (...args) {
  const opt = typeof args[0] === "object" ? args[0] : { port: args[0], host: args[1] };
  const host = opt.host || "localhost";
  if (!["127.0.0.1", "::1", "localhost"].includes(host)) {
    process.stderr.write(`[netblock] refused outbound connect to ${host}:${opt.port}\n`);
    throw new Error(`outbound access blocked by test harness (${host}:${opt.port})`);
  }
  return orig.apply(this, args);
};
