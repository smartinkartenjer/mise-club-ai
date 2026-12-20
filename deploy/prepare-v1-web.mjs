// Prepares v1's site for the server, at image build time only. v1's code in git stays exactly as it
// was before AI (CI checks it against tag v1-before-ai); these edits exist only inside the image:
//   1. the "Old version / New version" switch in the header (same component file as v2)
//   2. serving under a base path (martinrajs.com/mise-club): Next's basePath, plus the three places
//      v1 builds URLs by hand (API fetches, meal images, the flash message's page check)
// Each edit checks its anchor appears exactly as expected, so a changed v1 fails the build loudly.
// Usage, from v1's web folder:  node prepare-v1-web.mjs <path to version-switch.tsx>
import fs from "node:fs";

const [, , switchFile] = process.argv;
const BASE = 'process.env.NEXT_PUBLIC_BASE_PATH ?? ""';

function edit(file, from, to, times = 1) {
  const s = fs.readFileSync(file, "utf8");
  const found = s.split(from).length - 1;
  if (found !== times) {
    console.error(`prepare-v1-web: expected ${times} × ${JSON.stringify(from)} in ${file}, found ${found}`);
    process.exit(1);
  }
  fs.writeFileSync(file, s.split(from).join(to));
}

// 1. Version switch
const anchor = '        <div className="ml-auto flex items-center gap-5">\n';
edit("src/components/header.tsx", anchor,
  anchor + '          <VersionSwitch current="v1" loggedIn={!!member} sessionKnown={data !== undefined} />\n');
edit("src/components/header.tsx", 'import { btn } from "@/lib/ui";',
  'import { btn } from "@/lib/ui";\nimport { VersionSwitch } from "./version-switch";');
fs.copyFileSync(switchFile, "src/components/version-switch.tsx");

// 2. Base path (empty unless MISE_BASE_PATH is set when building)
edit("next.config.ts", "const nextConfig: NextConfig = {\n",
  "const nextConfig: NextConfig = {\n  basePath: process.env.MISE_BASE_PATH || undefined,\n" +
  '  env: { NEXT_PUBLIC_BASE_PATH: process.env.MISE_BASE_PATH ?? "" },\n');
edit("src/lib/api.ts", "fetch(path, ", `fetch((${BASE}) + path, `, 2);
edit("src/components/meal-image.tsx", "<Image src={src}", `<Image src={(${BASE}) + src}`);
edit("src/components/flash.tsx", "path ?? window.location.pathname",
  `path ?? (window.location.pathname.slice((${BASE}).length) || "/")`);

console.log("v1 prepared: version switch and base path support added.");
