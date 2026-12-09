import { spawn } from "node:child_process";
import { createServer, request } from "node:http";

// Exercise the built frontend through the same API split as the Nginx gateway.
const host = "127.0.0.1";
const next = spawn(
  process.execPath,
  ["node_modules/next/dist/bin/next", "start", "--hostname", host, "--port", "3111"],
  { stdio: "inherit", windowsHide: true },
);
const server = createServer((incoming, outgoing) => {
  const port = incoming.url?.startsWith("/api/") ? 8110 : 3111;
  const upstream = request(
    { hostname: host, port, method: incoming.method, path: incoming.url, headers: incoming.headers },
    (response) => {
      outgoing.writeHead(response.statusCode ?? 502, response.headers);
      response.pipe(outgoing);
    },
  );
  upstream.on("error", () => {
    if (!outgoing.headersSent) outgoing.writeHead(502);
    outgoing.end();
  });
  incoming.on("aborted", () => upstream.destroy());
  incoming.pipe(upstream);
});
next.on("exit", (code) => server.close(() => process.exit(code ?? 1)));
for (const signal of ["SIGINT", "SIGTERM"]) {
  process.on(signal, () => {
    next.kill();
    server.close();
  });
}
server.listen(3110, host);
