# Themes

Colour themes people made for [AbsentMotion](https://github.com/Comett1225/AbsentMotion). Each folder holds one theme: `<name>.json` (at most 64 KB) and `item.json` (its details).

## Using a theme

In AbsentMotion, open **Home > Community**, pick **Themes**, tap a theme and tap **Apply**.

You can also download a theme's `.json` file and open it with **Settings > Select your theme > Import theme file…**.

A theme has no picture file: the app draws a preview with the theme's own colours.

## Making your own theme

In AbsentMotion, open **Settings > Select your theme > Create theme…**, make your theme, tap **Export** and send the `.json` file with the [Community form](https://forms.gle/Xyn4TiKNJ9kUPQ7x8) (choose **Theme**).

A theme file is a JSON object of colours written as `#RRGGBB` or `#AARRGGBB`, with an optional `name` (at most 40 characters). Colours can also be set for one kind of device only, inside a `phone`, `tablet` or `computer` object. Colours a theme leaves out keep the AbsentMotion default.
