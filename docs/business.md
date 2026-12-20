# Mise Club: the business

Mise Club is a made-up Sydney **dinner subscription**, built as a job-application demo. Every person, supplier, price and number here is invented. Nothing copies a real business.

This file is the source of truth for the sample data, the menu, and how v1 and v2 behave. When the app and this file disagree, fix one of them so they match.

---

## 1. Snapshot

| | |
|---|---|
| What it sells | One dinner a night, on the nights each member chooses. Each dinner comes **ready to heat** (cooked by the kitchen) or **cook it yourself** (a meal kit). |
| Where | Sydney metro, 4 delivery zones (section 7) |
| Founded | February 2026 |
| Kitchen | A rented unit in a shared commercial kitchen, Marrickville. Runs 7 days a week. |
| Members | 200 have ever joined: 158 active, 12 paused, 30 cancelled |
| Dinners a week | About 690, or about 100 a night |
| Serves a week | About 1,600 |
| Revenue | About $21,500 a week, or about $1.1 million a year |
| Staff | 16 people, about 12 full-time equivalent (section 9) |

---

## 2. Plans and prices

A member picks a **plan size**, their **regular nights** and a **default format**.

| Plan | Serves per dinner |
|---|---|
| Solo | 1 |
| Two | 2 |
| Family | 4 |

| Format | What arrives | Time to dinner | Price per serve |
|---|---|---|---|
| **Ready to heat** | Cooked by the kitchen, chilled | 5–10 minutes | **$14.50** |
| **Cook it yourself** | Pre-portioned ingredients and a recipe card | 20–40 minutes | **$12.50** |

- **Premium dinners** cost $3.00 more per serve, in either format.
- **Delivery is included.**
- **Regular nights:** members choose at least 3 a week. They can then skip any single night, or add a night that isn't one of their regular ones.
- **Format:** the member's default applies to every dinner, and they can switch any single dinner to the other format.
- **Example:** a Two member on Monday to Friday, ready to heat, pays 5 × 2 × $14.50 = **$145.00 a week**.
- **Payment is simulated.** Scope has no payment provider, so a dinner counts as "charged" when it locks at its cut-off. The app shows a stored card as "Visa ending 4242".
- **Credits** for problems go on the member's account (section 8).

---

## 3. The daily cycle

Mise Club delivers every day, 4–7pm. Each dinner has its own timeline, counted back from its date D:

| When | What happens | Who |
|---|---|---|
| Wednesday 9am, the week before | Menus go live for the whole next week, Monday to Sunday | Head chef |
| Until D−2, 11:59pm | Members choose or change their dinner, switch format, skip, or add the night | Members |
| **D−2, 11:59pm** | **Cut-off.** The dinner locks. No choice means Chef's choice (below). The dinner is charged. | System |
| D−1, 6am | Orders for night D are totalled. In v1 the ops lead uses a spreadsheet; in v2 the kitchen agent drafts the prep list and supplier order. | Ops lead / kitchen agent |
| D−1, by 10am | The head chef approves the supplier order, and it is sent | Head chef, ops lead |
| D, 6–8am | Suppliers deliver. Goods are checked in and stock is updated. | Kitchen team |
| D, 8am–1pm | Ready-to-heat dinners are cooked, chilled and packed. Kits are portioned and packed. Dinners are marked **Packed** at 1pm. | Kitchen team |
| D, 2pm | The courier collects. Dinners are marked **Out for delivery**. | Courier |
| D, 4–7pm | Delivery window. Dinners are marked **Delivered** at 7pm. | Courier |
| D+1, 10am | Ask for a rating. **v2 only.** | Chat helper |

Example: Wednesday's dinner locks on Monday at 11:59pm, its supplies are ordered on Tuesday, and it is cooked and delivered on Wednesday.

**Chef's choice:** if a member hasn't chosen by the cut-off, they get the most popular dinner on that night's menu that avoids their allergens and, for vegetarian members, meat and fish. If none of the 4 qualify, the dinner is **held** and customer care calls the member. That happens about once a night.

**Status flow for each dinner:**

`upcoming → chosen → locked → packed → out_for_delivery → delivered`

- **Before the cut-off:** an `upcoming` or `chosen` dinner can be `skipped`, and unskipped again.
- **At the cut-off:** a dinner that Chef's choice can't fill becomes `held`.
- **After locking:** packed, out for delivery and delivered are worked out from the clock, never stored.
- **In the demo:** a clock setting moves statuses along, because there is no real courier.

---

## 4. The menu

### How it works

- **Recipe library:** 40 recipes (below). Every recipe is available in both formats.
- **Daily menu:** 4 dinners every night, one in each slot:

  | Slot | Rule |
  |---|---|
  | **Meat** | Chicken, beef, lamb, pork or duck |
  | **Fish** | Salmon, barramundi, hake or prawns |
  | **Vegetarian** | Vegetarian or vegan |
  | **Family** | Any other recipe with spice 0 or 1 |

- **Gluten-free:** at least 1 of the 4 dinners each night is gluten-free.
- **No repeats:** a recipe can't come back within 3 nights of its last appearance. Recipes that haven't been on the menu for a while are more likely to be picked.
- **New** marks a recipe on the first night it appears. The library started with 34 recipes in February 2026. Six were added since: #35 on 8 Oct, #36 on 5 Nov, #37 on 3 Dec, #38 on 24 Dec, and #39 and #40 on 7 Jan 2027.
- **Cook it yourself:** members bring oil, salt, pepper and water. Everything else is in the kit.

### Allergen codes

These follow the Australian list of food allergens that must be declared.

| Code | Allergen | Code | Allergen |
|---|---|---|---|
| G | Gluten (wheat, barley, rye, oats) | P | Peanut |
| D | Milk | T | Tree nuts |
| E | Egg | S | Sesame |
| F | Fish | Y | Soy |
| C | Crustacea | L | Lupin |
| M | Mollusc | | |

**Diet tags:** Veg (vegetarian), Vegan, GF (gluten-free), DF (dairy-free). GF and DF are worked out from the allergen list, so they can never disagree with it.

### Recipe library (40)

Spice runs from 0 (none) to 3 (hot). ★ marks a premium dinner. "Min" is the cook-it-yourself time; ready to heat takes 5–10 minutes.

| # | Dinner | Cuisine | Protein | Diet | Allergens | Min | Spice |
|---|---|---|---|---|---|---|---|
| 1 | Miso salmon with sesame greens and jasmine rice | Japanese | Salmon | GF, DF | F, Y, S | 25 | 0 |
| 2 | Lamb kofta flatbreads with tzatziki | Middle Eastern | Lamb | | G, D | 25 | 1 |
| 3 | Pumpkin and sage risotto | Italian | None | Veg, GF | D | 35 | 0 |
| 4 | Chicken laksa | Malaysian | Chicken | GF, DF | C, Y | 30 | 2 |
| 5 | Black bean tacos with lime slaw | Mexican | Beans | Vegan, GF, DF | | 20 | 1 |
| 6 | Garlic lemon chicken with roast potatoes and broccolini | Modern Australian | Chicken | GF, DF | | 35 | 0 |
| 7 | Mushroom pappardelle | Italian | None | Veg | G, E, D | 25 | 0 |
| 8 | Chipotle beef bowl | Mexican | Beef | GF | D | 25 | 2 |
| 9 | Halloumi and freekeh salad | Mediterranean | Halloumi | Veg | G, D | 20 | 0 |
| 10 | Lemon herb salmon with pearl couscous | Mediterranean | Salmon | | F, G, D | 25 | 0 |
| 11 | ★ Beef rump with roast potatoes and rocket | Modern Australian | Beef | GF | D | 30 | 0 |
| 12 | Roast eggplant rigatoni | Italian | None | Veg | G, D | 30 | 1 |
| 13 | Lemon chicken with broccolini and chickpeas | Mediterranean | Chicken | GF | D | 25 | 0 |
| 14 | Slow-cooked beef ragu with pappardelle | Italian | Beef | | G, E, D | 30 | 0 |
| 15 | Chickpea and roast vegetable curry with coconut rice | Indian | Chickpeas | Vegan, GF, DF | | 30 | 2 |
| 16 | Roast cauliflower dahl | Indian | Lentils | Vegan, GF, DF | | 30 | 1 |
| 17 | Teriyaki chicken rice bowl | Japanese | Chicken | DF | G, Y, S | 20 | 0 |
| 18 | Thai basil pork stir-fry | Thai | Pork | DF | G, Y, F | 15 | 3 |
| 19 | ★ Prawn and chorizo paella | Spanish | Prawns | GF, DF | C | 35 | 1 |
| 20 | ★ Barramundi with salsa verde and crushed potatoes | Modern Australian | Barramundi | GF, DF | F | 25 | 0 |
| 21 | Korean beef bulgogi with kimchi rice | Korean | Beef | DF | G, Y, S, F | 20 | 2 |
| 22 | Pork and fennel sausage orecchiette | Italian | Pork | | G, D | 25 | 1 |
| 23 | Tofu katsu curry | Japanese | Tofu | Vegan, DF | G, Y | 30 | 1 |
| 24 | ★ Spiced lamb shoulder with freekeh and pomegranate | Middle Eastern | Lamb | | G, T, D | 35 | 1 |
| 25 | Lemongrass chicken noodle salad | Vietnamese | Chicken | GF, DF | F, P | 20 | 1 |
| 26 | ★ Hoisin duck pancakes | Chinese | Duck | DF | G, Y, S | 25 | 0 |
| 27 | Potato gnocchi with burnt butter, peas and ricotta | Italian | None | Veg | G, E, D | 20 | 0 |
| 28 | Fish tacos with chipotle mayo | Mexican | Hake | DF | F, E, G | 20 | 2 |
| 29 | Shakshuka with feta and flatbread | Middle Eastern | Eggs | Veg | E, D, G | 25 | 2 |
| 30 | Chicken souvlaki with Greek salad | Greek | Chicken | | D, G | 25 | 0 |
| 31 | Satay tofu with greens and rice | Indonesian | Tofu | Vegan, DF | P, Y, G | 20 | 1 |
| 32 | Moroccan beef tagine with couscous | North African | Beef | DF | G | 35 | 1 |
| 33 | Sri Lankan fish curry | Sri Lankan | Hake | GF, DF | F | 30 | 2 |
| 34 | Butter chicken with naan | Indian | Chicken | | D, G, T | 30 | 1 |
| 35 | Spinach and ricotta cannelloni | Italian | None | Veg | G, E, D | 40 | 0 |
| 36 | Pork gyoza noodle soup | Japanese | Pork | DF | G, Y, S | 20 | 1 |
| 37 | Mexican stuffed sweet potatoes | Mexican | Beans | Vegan, GF, DF | | 35 | 1 |
| 38 | Chicken pesto pasta with semi-dried tomatoes | Italian | Chicken | | G, D, T | 20 | 0 |
| 39 | Salmon poke bowl | Hawaiian | Salmon | DF | F, Y, S, G | 15 | 1 |
| 40 | Mushroom and lentil cottage pie | Modern Australian | Lentils | Veg, GF | D | 40 | 0 |

**Library counts:**
- **Slot pools:** 19 meat, 7 fish (6 before #39 launches) and 14 vegetarian (6 of them vegan) recipes.
- **Other:** 16 gluten-free recipes and 5 premium.

### Ingredients (for v2's kitchen agent)

- **Ingredient list:** about 120 ingredients. Each has a unit (g, ml or each), a supplier, a pack size and a price per pack.
- **Recipe ingredients:** each recipe lists 6–10 ingredients with the amount per serve. The allergens on a recipe's ingredients must add up to the recipe's allergens.
- **When it's built:** this data arrives with v2. v1 doesn't need it.

---

## 5. Suppliers and stock

| Supplier (made up) | Supplies | Order by | Delivers | Minimum order |
|---|---|---|---|---|
| Greenline Produce | Fruit, vegetables, herbs | Daily, 10am | Next day, 6am | $120 |
| Harbour & Hill Meats | Beef, lamb, pork, chicken, duck | Daily, 10am | Next day, 7am | $150 |
| Southern Catch Seafood | Salmon, barramundi, hake, prawns | Daily, 10am | Next day, 6am | $100 |
| Pantry Wholesale Co. | Rice, pasta, spices, sauces, dairy, tofu | Mon and Thu | 2 days | $200 |
| Boxwell Packaging | Trays, bags, liners, ice packs, labels | Monthly | 3 days | $150 |

- **Fresh goods** are ordered every day for the next day's dinners, plus 5% buffer, rounded up to whole packs.
- **Pantry goods and packaging** stay in stock with minimum levels, and are reordered twice a week.
- **Waste target:** under 5% of fresh goods by value.
- **Ready-to-heat dinners** are cooked on the day of delivery and kept chilled until the courier collects at 2pm.

**Low stock or a supplier short:** the item is flagged to the head chef. The chef can swap in another ingredient that adds no new allergen, or replace the dinner on a future menu. Members who chose a dinner that changes are contacted.

---

## 6. Allergies and food safety

- **Allergies at sign-up:** members tick their allergies when they join, using the 11 codes in section 4.
- **Hard rule:** allergies are enforced by fixed database rules in both versions. A dinner containing one of a member's allergens can't be chosen, and Chef's choice never picks it. The AI never makes this decision.
- **Labels:** every dinner is labelled with its full allergen list.
- **Not allergen-free:** the kitchen handles all 11 allergens, so Mise Club never claims a dinner is allergen-free. The site says: "Prepared in a kitchen that handles all major allergens."
- **Kitchen agent (v2):** lists allergy dinners separately, so they're cooked and packed apart and double-checked.

---

## 7. Delivery

| Zone | Example suburbs | Window |
|---|---|---|
| Inner West | Marrickville, Newtown, Leichhardt, Ashfield | Every day, 4–7pm |
| City & East | Surry Hills, Paddington, Bondi, Randwick | Every day, 4–7pm |
| Lower North Shore | North Sydney, Crows Nest, Mosman, Chatswood | Every day, 4–7pm |
| Inner South | Mascot, Rockdale, Kogarah, Sydenham | Every day, 4–7pm |

- **Courier:** a made-up partner, "CityRun Couriers", collects at 2pm daily.
- **Packaging:** dinners come in an insulated bag with ice packs that keeps them cold for up to 8 hours. Members choose a leave-at spot such as "Front door".
- **Outside the 4 zones:** postcodes go on a waitlist, and sign-up is blocked.
- **On time:** about 95% of dinners arrive in the window. About 4% are late, and about 1% are missed or damaged.

---

## 8. Customer care

**Channels in v1:** a contact form (emailed to the care inbox) and a phone line, open every day 9am–5pm. No live chat.

**Volume:** about 90 contacts a week, each taking about 6 minutes on average. That is about 9 hours of care time a week. v2's "hours saved" is measured against it.

| Reason | Share | Can v2's chat handle it? |
|---|---|---|
| "Where's my dinner?" / delivery time | 25% | Yes, from order status |
| Help choosing, changing or skipping nights | 20% | Yes |
| Missing or damaged dinner | 15% | No, hand to a person (credit needed) |
| Allergen or ingredient question | 10% | Yes, from recipe data, with care |
| Billing or charge question | 10% | Partly. Explain the charge, hand off disputes |
| Pause or cancel | 10% | Offer a pause, then hand to a person |
| Heating or cooking question | 10% | Yes, from the recipe card |

**Credits:**
- Missing or damaged dinner: a credit for that dinner.
- More than 2 hours late: $5.
- Never delivered: the dinner is refunded as a credit.

**Pause:** members can pause for 1–4 weeks on the site.

**Cancel:** in v1, the cancel page is a form that goes to care. A person calls or emails within 1 business day, then cancels. Every visit to the cancel page is logged. v2's cancel-risk score uses those visits.

---

## 9. Team

All names are made up. The 🖥 column shows who logs into the app in v2.

| Person | Role | Hours | What they do | 🖥 |
|---|---|---|---|---|
| Nadia | Founder and CEO | Full time | Growth, money, partners. Reads the CEO page in v2. | Yes |
| Tom | Head chef | Full time | Menus and recipes. Approves the daily supplier order. | Yes |
| Leah, Sione | Sous chefs | Full time, rostered across 7 days | Run each day's cooking and packing | |
| Kofi, Mai, Ravi, Elle, Josh | Cooks and packers | Casual, about 0.6 FTE each | Check-in, cooking, portioning, packing | |
| Ben | Ops lead | Full time | Orders, stock, suppliers, courier. Owns the spreadsheet in v1. | Yes |
| Priya | Customer care lead | Full time | Inbox, phone, credits, cancel calls | Yes |
| Jordan, Amira | Customer care | Part time, weekdays and weekends, 0.6 FTE each | Inbox and phone | Yes |
| Ana | Marketing | Part time, 0.6 FTE | Newsletter, social, win-back offers | Yes |
| (open role) | Senior AI Engineer / AI Evangelist | Full time | Builds v2 | |

**Total:** 16 people (one of them the open role), about 12 FTE.

**Capacity:** with this roster the kitchen can make up to 150 dinners a night. At about 100 a night it runs at roughly two-thirds.

---

## 10. Members (sample data)

**Who:** 200 members joined between Feb and Dec 2026.

| Status at demo time | Count |
|---|---|
| Active | 158 |
| Paused | 12 |
| Cancelled | 30 |

**Plans:**
- **Size:** about 20% Solo, 50% Two and 30% Family.
- **Format:** about 60% default to ready to heat and 40% to cook it yourself.
- **Regular nights:** 3 to 7 a week, about 4.3 on average. Weeknights are more popular than weekends.

**Behaviour mix:**

| Type | Share | Pattern |
|---|---|---|
| Steady | 55% | Rarely skip, mostly rate 4–5 |
| Busy | 20% | Skip often, but stay |
| Picky | 15% | Rate lower, change dinners a lot |
| Drifting | 10% | Logins drop, then skip, then cancel |

The cancel-risk score has to catch the Drifting members without flagging too many Busy ones.

**History:** 26 weeks of history, from Thu 9 Jul 2026 to Sun 3 Jan 2027. It includes dinners, skips, chosen dinners and formats, logins, cancel-page visits and contact-form messages.

**Ratings:** the sample data includes ratings (1–5 stars, plus an optional comment) for delivered dinners. v1 has no rating screen, so v1 doesn't show them. They stand in for the history v2 would have gathered, so its picks and risk scores work from day one.

**Allergies:** about 25% of members have at least one allergy. The most common are G, D and nuts (P/T); a few have F or C.

**Diet:** about 15% of members are vegetarian. There's no vegan plan: each night has only one vegetarian slot, so a vegan member could often find nothing. Vegan dinners are still tagged and can be filtered.

**Demo clock:** fixed at **Monday 4 Jan 2027, 10am**.
- **Cut-off:** it's cut-off day for Wednesday 6 January's dinners.
- **Menus:** the menus for 4–10 January are live, and the next week's go live on Wednesday 6 January at 9am.

---

## 11. Numbers the business watches

These are the v1 baseline figures. v2 is compared against them.

| Measure | v1 value |
|---|---|
| Dinners a week | About 690 |
| Nights skipped | About 11% of scheduled nights (around 20% over Christmas) |
| Monthly cancel rate | About 3.5% of active members |
| Average dinner value | About $34 |
| Gross margin | About 40% (food about 30% of revenue, packaging and delivery about 22%, cooking labour in the rest) |
| Cost to win a member | About $90 |
| Care contacts a week | About 90, about 9 hours |
| Time to answer a contact | About 4 business hours |
| Daily ordering time | About 45 minutes of Ben's time each day (spreadsheet), plus 10 minutes of Tom's checking |
| Cancels the team sees coming | Close to none. In v1 the team only learns when the member asks to cancel. |

---

## 12. What each version does with this

### v1, the "before" (members only)

Members can:
- Sign up, choosing a plan size, regular nights, default format, delivery zone and allergies
- Browse the daily menus by date, with filters and an exact-word search
- Choose a dinner for each night, switch its format, skip a night or add one, until each night's cut-off
- See the status of each dinner
- Pause, send the contact form, and use the cancel request form

Behind the scenes:
- Status changes are driven by the demo clock.
- The kitchen and care teams work outside the app (spreadsheet and inbox). That gap is what v2 fills.

### v2, the "after" (adds)

**For members** (an "Ask Mise" button on every page once logged in):
- **Chat helper:** a short taste quiz on first use; dinners picked for their open nights, each with a one-line reason from their own ratings and tastes; changes asked for in plain words (choose, swap, skip, add, format, pause, allergies). Every change appears as a card and happens only when the member taps Confirm, and it goes through the same rules as v1, so an allergen can never be chosen.
- **Ratings:** the day after delivery, the chat asks for 1–5 stars.
- **Hand-off:** a member can ask for a person at any time. If the AI is unavailable, the chat offers a person instead.
- **Cancelling:** saying "cancel" passes the request straight to a person and shows a one-tap offer to pause for 2 weeks. The helper never argues.
- **My tastes page:** everything the helper has saved (likes, dislikes, spice, cooking time, household, notes, past-chat summaries). Members can edit it, delete the profile, or delete their chat history.

**For staff** (logins `nadia`, `tom`, `ben`, `priya`, `jordan`, `ana` `@staff.example.com`, password `mise-demo`):
- **Kitchen (Tom, Ben):** each night's prep list, allergy orders and supplier orders, worked out in code and checked against stock, with flags such as low stock or a missed supplier minimum. Claude adds a short brief. Nothing is sent until the head chef approves.
- **Inbox (Priya, Jordan):** hand-offs from the chat, with the conversation, to reply to.
- **At risk (Ana):** a weekly cancel-risk score of 0–100 for every live member, from fixed rules: skipped 30%+ of nights (25 points), average rating under 3 (20), activity halved (15), a complaint (20), a cancel-page visit (20). 70+ is high, 40–69 is watch. Each high member gets a win-back email draft for Ana to edit and send.
- **CEO page (Nadia):** chats handled, hand-offs, hours of care time saved, eval scores, AI cost per chat and per day, and risk counts.
- **Evals:** scores for every AI feature, and the nightly code review log.

**Which model does what:** Claude Haiku 5.5 runs the chat, summaries, complaint tags and win-back drafts. Claude Sonnet 5.5 writes the kitchen brief and the nightly code review. In the chat test set Haiku scored as well as Sonnet (Haiku 98% across five runs; Sonnet 19 of 20 in one run) at about one eighteenth of the cost. AI spending stops for the day at $5.

---

## 13. Images

| Set | Count | Status |
|---|---|---|
| Dinner photos | 40, one per recipe | Done. Overhead, off-white ceramic, soft daylight. In `v1/web/public/img/recipes/`, labelled in the app as AI-generated illustrations. |
