import { readFile, writeFile, mkdir, readdir } from "node:fs/promises";
import { createHash } from "node:crypto";
const html = await readFile("dist/index.html", "utf8");
for (const [role, name, color] of [
  ["elderly", "Sevili Companion", "#5846aa"],
  ["caregiver", "Sevili Caregiver", "#277363"],
  ["family", "Sevili Family", "#a55567"],
]) {
  await mkdir(`dist/${role}`, { recursive: true });
  await writeFile(
    `dist/${role}/index.html`,
    html
      .replace(
        "</head>",
        `<link rel="manifest" href="/${role}/manifest.webmanifest" /></head>`,
      )
      .replace(/<title>.*?<\/title>/, `<title>${name}</title>`)
      .replace("/icons/elderly-192.png", `/icons/${role}-192.png`)
      .replace('content="#5042a3"', `content="${color}"`),
  );
}
const assets = (await readdir("dist/assets")).map((name) => "/assets/" + name);
await writeFile("dist/app-assets.json", JSON.stringify(assets));
const worker = await readFile("dist/sw.js", "utf8");
const revision = createHash("sha256")
  .update(html + worker)
  .digest("hex")
  .slice(0, 12);
await writeFile(
  "dist/sw.js",
  worker.replace("sevili-role-shell-v1", `sevili-role-shell-${revision}`),
);
