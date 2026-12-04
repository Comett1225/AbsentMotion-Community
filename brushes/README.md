# Brushes

Drawing brushes people made for [AbsentMotion](https://github.com/Comett1225/AbsentMotion). Each folder holds one brush: `<name>.ambrush` (at most 1 MB) and `item.json` (its details).

## Using a brush

In AbsentMotion 5.5 or later, open a drawing (or **Draw on Layer**, or the **Mask Brush**), pick the **Brush** tool, open its settings, tap **Brush type** and then **More brushes…**. The **Community** list shows every brush here; tap one to add it and draw with it. Added brushes stay in the **Installed** list.

You can also download an `.ambrush` file and add it with **Import brushes** in the same window.

A brush has no picture file: the app draws a sample stroke with the brush itself, so the picture always matches the brush.

## Making your own brush

An `.ambrush` file is a ZIP archive with up to three files:

| File | Needed | What it is |
| --- | --- | --- |
| `brush.json` | yes | the brush's name and settings |
| `tip.png` | no | the brush tip: the shape stamped along the stroke |
| `texture.png` | no | a paper or grain texture the stroke is seen through |

Nothing else may be in the archive.

### brush.json

```json
{
  "format": "absentmotion-brush",
  "version": 1,
  "name": "Dry Ink",
  "creator": "Your name",
  "hardness": 1,
  "minSize": 0.3,
  "curve": 1,
  "spacing": 0.12,
  "flow": 0.8,
  "fade": 0.2,
  "grain": 0.6,
  "grainSize": 1
}
```

| Setting | Range | Meaning |
| --- | --- | --- |
| `name` | 1 to 80 characters | the name shown in the app |
| `creator` | up to 80 characters | you |
| `hardness` | 0 to 1 | edge of the round tip when there is no `tip.png` (1 = sharp, 0 = very soft) |
| `minSize` | 0 to 1 | size at the lightest pressure, as a share of the full size (1 = pressure does not change the size) |
| `curve` | 0.1 to 5 | how pressure grows the size (1 = evenly, above 1 = thin until pressed hard) |
| `spacing` | 0 to 2 | gap between two stamps of the tip, as a share of the brush size (0.1 = every tenth of the size) |
| `flow` | 0.01 to 1 | strength of each stamp; low flow builds up where you paint again |
| `fade` | 0 to 1 | how much light pressure makes the stroke see-through |
| `grain` | 0 to 1 | how strongly the texture shows (0 = not at all) |
| `grainSize` | 0.05 to 1000 | size of one texture pixel on the canvas |

Settings you leave out take the values above. Unknown settings are refused.

### Pictures

- `tip.png` and `texture.png` are PNG pictures of at most 1024 × 1024 pixels and 512 KB each. 256 × 256 or smaller is plenty.
- Only the picture's **transparency** counts: opaque pixels paint, transparent pixels don't. The colour comes from the colour the person picks. The easiest way is a white shape on a transparent background.
- Crop the tip close to its shape: the tip is stamped at the middle of the picture.
- A texture should tile without seams.

### Brushes from other apps

AbsentMotion can also import Photoshop `.abr` (picture tips), Procreate `.brush` and `.brushset`, Krita `.kpp` and `.bundle`, GIMP `.gbr`, `.gih` and `.vbr`, MyPaint `.myb` files and plain pictures straight into your own brush list. To share a brush here, it has to be your own work, saved as an `.ambrush` as described above: brushes that came with another app, or from a paid or "personal use only" pack, are not allowed.

## Sharing it

Upload the `.ambrush` file to any file hosting website and send the link with the [Community form](https://forms.gle/Xyn4TiKNJ9kUPQ7x8). Write in the description that it is a brush and what it is good for. Brushes are shared under CC BY 4.0 like everything else here.

## For the maintainer

```
python3 scripts/community.py add brush.ambrush --description "..." --tags "Ink, Sketch"
```

`add` checks the archive (only the three files, `brush.json` settings in range, PNG pictures within the size limits), copies it to `brushes/<name>/<name>.ambrush`, writes `item.json` and rebuilds `index.json`. `check` runs the same checks on every brush and refuses a `thumb.webp` or a `thumbnail` field: the app draws the brush itself.
