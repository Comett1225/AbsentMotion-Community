# Tools

Custom tools people made for [AbsentMotion](https://github.com/Comett1225/AbsentMotion). A tool is a small program that adds something to the app: a form in **Home > Tools**, a button in a layer's tools, a label at the top of the editor, or a background for Home.

Each folder holds one tool:

- `<name>.amtool`: the signed package (at most 2 MB). This is what the app downloads.
- `logo.svg`: the tool's logo, copied out of the package. The app shows it as the tile.
- `item.json`: the tool's details.
- `src/` and `wasm/`: the tool's source, so anyone can read it. The app does not download these.

## Using a tool

In AbsentMotion 5.5 or later, open **Home > Community > Tools**, tap a tool, read what it may do, and tap **Add**. You find it in **Home > Tools**, where you can turn it on or off, change its settings, or remove it.

Tools can only be added from Community. Normal builds of the app do not open `.amtool` files.

Every tool here is checked and signed by the maintainer before it appears. The app refuses a tool that is not signed, or that was changed after it was signed. If a tool turns out to be harmful, it is turned off in every app that opens Community.

## Making your own tool

A tool is written in JavaScript. Heavy maths can go in WebAssembly modules built from Rust or C. The full guide, with every setting, event and permission, is [docs/TOOLS.md](https://github.com/Comett1225/AbsentMotion/blob/main/docs/TOOLS.md) in the AbsentMotion repository.

An `.amtool` file is a ZIP archive with these files side by side, without folders:

| File | Needed | What it is |
| --- | --- | --- |
| `tool.json` | yes | the tool's id, name, version, creator, description, `minVersion`, permissions and fields |
| `main.js` | yes | the tool's code (at most 256 KB) |
| `logo.svg` | yes | the logo (at most 16 KB) |
| `*.wasm` | no | up to 4 WebAssembly modules, at most 1 MB each |
| `README.md` | no | how to use the tool |
| `LICENSE` or `LICENSE.txt` | no | the tool's licence |
| `signature.json` | no | added by the maintainer when the tool is signed |

Nothing else may be in the archive. It unpacks to at most 4 MB.

To make the package, run this in the AbsentMotion repository:

```
java tools/ToolPack.java pack my-tool my-tool.amtool
```

It packs the files above from the `my-tool` folder and leaves out everything else. The package is not signed.

## Sharing it

- Upload the tool's folder (as a ZIP) or the unsigned `.amtool` to any file hosting website.
- Send the link with the [Community form](https://forms.gle/Xyn4TiKNJ9kUPQ7x8) and choose **Tool**.
- Send the Rust or C source of every `.wasm` file with it.

A tool is only added when:

- the package is at most 2 MB;
- its code is readable: no minified, packed or hidden code;
- every `.wasm` file comes with its Rust or C source;
- it uses the network only if it declares the network permission and its hosts;
- it does what its description says and nothing else.

## Examples

- [text-physics](text-physics): drops text with gravity onto a floor and makes keyframes. Its maths is a WebAssembly module built from C, with the same code in Rust.
- [background-gradient](background-gradient): gives Home a gradient background in your colours.
- [haptics-demo](haptics-demo): plays each vibration a tool can use.
- [build-timer](build-timer): shows at the top of the editor how long you have worked on a project.

## Licence

See [LICENSE-ITEMS.md](../LICENSE-ITEMS.md).

## For the maintainer

```
python3 scripts/community.py add tools/<name>/<name>.amtool --tags "..."
python3 scripts/community.py revoke tools/<name>/<name>.amtool
```

- Scan and sign a tool privately first. `add` refuses a package that is not signed with the tools key.
- `add` checks the archive and `tool.json`, checks the signature with `java scripts/ToolVerify.java` when Java is installed, copies the package to `tools/<name>/<name>.amtool` and its logo to `tools/<name>/logo.svg`, writes `item.json` and rebuilds `index.json`. The folder name comes from the tool's `id`. Title, creator and description come from `tool.json` unless you pass `--title`, `--creator` or `--description`.
- To update a tool, delete its `item.json` and add the new package. The `src/` and `wasm/` folders stay.
- `revoke` takes a package or its package hash and adds the hash to `revoked-tools.json`. `index.json` lists it under `revokedTools`, and every app that opens Community turns that tool off. Then remove the tool's folder: `check` refuses a revoked package that is still listed.
