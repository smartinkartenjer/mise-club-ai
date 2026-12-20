# Mise Club v1 design (before AI)

Mockups made with Higgsfield (GPT Image 2.6, high quality, 2k) on 20 Dec 2026. They set the look of v1. v2 reuses this look and adds AI features on top.

| File | Screen |
|---|---|
| 00-style-guide.png | Colours, type, buttons, chips, meal card, status badges |
| 01-home.png | Home page for visitors |
| 02-menu.png | This week's menu, with the "Your box" sidebar (pick 4) |
| 03-review-box.png | Review and confirm the box |
| 04-deliveries-skip.png | Upcoming deliveries, with the skip-a-week dialog |
| 05-order-status.png | Order status: Packed, Out for delivery, Delivered |

## Rules for the build

- **Colours:** Paper `#FAF9F5`, Ink `#161616`, Bottle green `#1F4D3A` (main colour), Leaf `#DCE8DF` (light fills, tags), Tomato `#E5452F` (accent, sparingly: New badge, Skipped, current step, price), Stone `#8A877F` (muted text).
- **Type:** an editorial serif for headings and the wordmark (Fraunces or Newsreader from Google Fonts), and a grotesk sans for everything else (Inter or Manrope). Eyebrows are small uppercase labels with wide letter spacing.
- **Layout:** Swiss grid with 1px hairline rules, plenty of white space, square-ish corners (4–8px).
- **Header:** use the light header from screens 02–05 on every page. Screen 01's green bar is a one-off.
- **Buttons:** sentence case, as on the page screens, not the all-caps of the style guide. Filled green is the main action, outlined is the second action, underlined green text is for links.
- **Breadcrumb:** the active step is a bottle-green pill, not tomato as in 03, so tomato stays for warnings and status.

## Fix in the build, not in the mockups

- Cooking times are all "25 min" in the mockups. Real times come from the menu data.
- Meal names change from screen to screen. The build uses one seeded menu.
- The avatar in 02 is a photo of a person. Use an initial in a circle instead.
- Food photos are AI illustrations. If they are used in the app, label them as illustrations.
- v1 has no chat button or AI anywhere. v2 adds them.
