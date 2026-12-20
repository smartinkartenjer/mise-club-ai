// Adds the "Old version / New version" switch to v1's header, at image build time only.
// v1's code in git stays exactly as it was before AI (CI checks it against tag v1-before-ai).
// Usage, from v1's web folder:  node add-version-switch.mjs <path to version-switch.tsx>
import fs from "node:fs";

const [, , switchFile] = process.argv;
const header = "src/components/header.tsx";
const anchor = '        <div className="ml-auto flex items-center gap-5">\n';
const importLine = 'import { btn } from "@/lib/ui";';

let s = fs.readFileSync(header, "utf8");
if (s.split(anchor).length !== 2 || !s.includes(importLine)) {
  console.error("v1's header has changed: the version switch could not be added.");
  process.exit(1);
}
s = s.replace(anchor, anchor + '          <VersionSwitch current="v1" loggedIn={!!member} sessionKnown={data !== undefined} />\n');
s = s.replace(importLine, importLine + '\nimport { VersionSwitch } from "./version-switch";');
fs.writeFileSync(header, s);
fs.copyFileSync(switchFile, "src/components/version-switch.tsx");
console.log("Version switch added to v1's header.");
