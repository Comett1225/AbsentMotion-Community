# AbsentMotion Community

Things people made with [AbsentMotion](https://github.com/Comett1225/AbsentMotion): project bundles, layer presets, effects, drawing brushes, custom tools and colour themes.

**Share your own: [send it with the Community form](https://forms.gle/Xyn4TiKNJ9kUPQ7x8).** Upload the file to any file hosting website (an anonymous one, Google Drive or MEGA) and paste the link in the form.

## Using items

In AbsentMotion 5.2 or later, open **Home > Community**, tap an item, and tap **Add**.

You can also download an item file from GitHub and import it yourself:

- On a phone, open the downloaded file with AbsentMotion.
- On a computer, drag the file onto the AbsentMotion window.

A preset goes into **My Presets** instead of opening as a project. An effect goes into **Effects > Added**.

Brushes are in the drawing tools instead (AbsentMotion 5.5 or later): pick the **Brush** tool, open its settings, tap **Brush type**, **More brushes…** and **Community**. See [brushes/README.md](brushes/README.md).

Themes are in **Home > Community > Themes**: tap a theme and tap **Apply**. See [themes/README.md](themes/README.md).

Tools are in **Home > Community > Tools** (AbsentMotion 5.5 or later): tap a tool and tap **Add**. Tools can't be added from a file in normal builds of the app. See [tools/README.md](tools/README.md).

## Sharing your own

Only the maintainer adds items to this repository. Everything is checked by a person before it goes up.

- For a project bundle, open your project in AbsentMotion, go to **Export**, tap the arrow next to **Project Bundle**, and choose **Community bundle**.
- For a preset, go to **Home > Templates > My Presets**, open the preset's menu, and tap **Share to Community**. This saves a preset bundle: an `.absproj` file with the preset on its placeholder picture or video.
- Upload the `.absproj` file to any file hosting website: an anonymous one works, and so do Google Drive and MEGA. Anyone with the link must be able to download it.
- Paste the link in the [Community form](https://forms.gle/Xyn4TiKNJ9kUPQ7x8) (also at the top of the Community tab in the app) and choose Project, Preset, Effect, Tool or Theme.
- To make an effect, read [effects/README.md](effects/README.md): it explains the effect file, its settings and its shader, with an example.
- To make a brush, read [brushes/README.md](brushes/README.md): it explains the `.ambrush` file, its settings and its pictures.
- To make a theme, open **Settings > Select your theme > Create theme…**, tap **Export** and send the `.json` file. See [themes/README.md](themes/README.md).
- To make a tool, read [tools/README.md](tools/README.md). Choose **Tool** in the form and send the tool's folder, or an unsigned `.amtool` made with `java tools/ToolPack.java pack <folder> <out.amtool>` in the AbsentMotion repository. The maintainer checks and signs every tool before it appears.

## Rules

- Bundles must be 20 MB or smaller.
- Preset bundles must be 20 MB or smaller. Older `.xml` presets must be 1 MB or smaller.
- Effect files (`.json` or `.abmfx` packs) must be 512 KB or smaller. No effects taken or converted from another app's files.
- Every effect needs a small and a large thumbnail (see [Pictures](#pictures)). An effect without both is not added.
- Brush files (`.ambrush`) must be 1 MB or smaller and made by you: no brushes that came with another app or from a paid or personal-use-only pack.
- Tools (`.amtool`) must be 2 MB or smaller, with readable source and the Rust or C source of every `.wasm` file. A tool may not use the network unless it declares it.
- Edits can use clips from shows, anime, films and music videos. If you share someone else's edit, project, preset or art, credit them in the description. Paid assets are not allowed.
- If something you made was shared here and you want it taken down, contact **comett1225** on Discord.
- Items are shared under CC BY 4.0 per [LICENSE-ITEMS.md](LICENSE-ITEMS.md). Clips from shows, anime and films in an edit stay with their owners and are not part of that licence.

## Pictures

Every picture in the Community tab shows the item itself.

- A bundle's picture is a frame of its own project. The creator picks the moment and the square when exporting the Community bundle, and `scripts/community.py` copies that picture out of the bundle.
- A preset has no picture file. The app draws the preset itself on its placeholder and shows its most visible moment.
- A brush has no picture file either. The app draws a sample stroke with the brush.
- A theme has no picture file either. The app draws a preview with the theme's colours.
- A tool's picture is its logo: `logo.svg`, copied out of the package.
- Every effect has two pictures of its own in the item's `thumbs` folder, named after the effect's `id`:

| File | Shown | Size | Kind | At most |
| --- | --- | --- | --- | --- |
| `<id>.webp` | in lists and on tiles | 192 × 192 | WebP, still or animated (up to 3 seconds and 90 frames) | 150 KB |
| `<id>.hero.webp` | at the top of the effect's page | 720 × 720 | WebP, still | 150 KB |

- A pack of several effects is shown with the thumbnail of one of its effects: `cover` in its `item.json` names it (`add --cover <id>`; without it, `add` picks the effect with the most detailed thumbnail). A pack may instead have its own picture, `thumb.webp` (WebP, at most 4 MB, `add --thumbnail <file>`), named by `thumbnail` in its `item.json`.

  `scripts/community.py` refuses an effect whose pictures are missing, the wrong size or kind, or too big.

## Layout

```
README.md                       overview, usage, and rules
LICENSE-ITEMS.md                item licence (CC BY 4.0)
index.json                      generated index of all items
bundles/README.md               what goes in bundles/
bundles/<name>/<name>.absproj   Community bundle (at most 20 MB)
bundles/<name>/thumb.webp       bundle picture, copied out of the bundle
bundles/<name>/item.json        bundle details
presets/README.md               what goes in presets/
presets/<name>/<name>.absproj   preset bundle (at most 20 MB)
presets/<name>/<name>.xml       older layer preset (at most 1 MB)
presets/<name>/item.json        preset details
effects/README.md               how to make and share effects
effects/<name>/<name>.json      one effect (at most 512 KB)
effects/<name>/<name>.abmfx      effect pack, a ZIP of .json effects (at most 512 KB)
effects/<name>/thumbs/<id>.webp       small effect thumbnail (192 x 192, at most 150 KB)
effects/<name>/thumbs/<id>.hero.webp  large effect thumbnail (720 x 720, at most 150 KB)
effects/<name>/thumb.webp       optional picture of a pack (at most 4 MB)
effects/<name>/item.json        effect details
brushes/README.md               how to make and share brushes
brushes/<name>/<name>.ambrush   one brush (at most 1 MB)
brushes/<name>/item.json        brush details
tools/README.md                 how to make and share tools
tools/<name>/<name>.amtool      signed tool package (at most 2 MB)
tools/<name>/logo.svg           tool logo, copied out of the package
tools/<name>/item.json          tool details
tools/<name>/src/               the tool's source (not downloaded by the app)
tools/<name>/wasm/              Rust or C source of the tool's .wasm files
revoked-tools.json              package hashes of tools turned off in every app (optional)
scripts/community.py            maintainer script
scripts/ToolVerify.java         checks a tool package's signature
.github/workflows/check.yml     CI workflow
```

## For the maintainer

```
python3 scripts/community.py add FILE...
python3 scripts/community.py revoke PACKAGE_OR_HASH
python3 scripts/community.py index
python3 scripts/community.py check
python3 scripts/community.py selftest
```

- `add` adds `.absproj` files or `.xml` presets and updates `index.json`. A project bundle goes in `bundles/` and a preset bundle in `presets/`. A preset bundle must have one layer in a preset scene and no picture. `.xml` presets also accept `--creator`, `--description`, and `--tags`; preset bundles carry their own details. `.abmfx` and `.json` effects go in `effects/`; they need `--thumbs` (a folder holding `<id>.webp` and `<id>.hero.webp` for every effect) and take `--creator` (default: the effect's author), `--description`, `--tags`, and `--title` (needed for a pack whose file name is not a good title). To render thumbnails from an effect file, use `tools/community_thumbs.py` in the AbsentMotion repository.
- To add a tool, scan and sign it privately first, then run `python3 scripts/community.py add tools/<name>/<name>.amtool --tags "..."`. `add` refuses a package that is not signed (it runs `java scripts/ToolVerify.java` when Java is installed) and takes the title, creator and description from `tool.json`. See [tools/README.md](tools/README.md).
- `revoke` adds a tool package's hash to `revoked-tools.json`, so every app that opens Community turns that tool off.
- `index` rebuilds `index.json` from every `item.json` and `revoked-tools.json`.
- `check` verifies files, sizes, SHA-256 hashes, paths, limits, READMEs, and `index.json`, checks that every preset has one layer, re-checks every effect file (ids, names, settings, shader size and pack limits) and every effect's two thumbnails, re-checks every tool package, its signature and logo, and rejects a preset folder with a `thumb.webp` or a `thumbnail` in its `item.json`.
- `selftest` runs built-in tests in temporary folders.
