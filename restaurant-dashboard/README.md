# Restaurant admin dashboard (React + TypeScript)

Orders, menu, sales and staff accounts for one restaurant, made for a busy evening on a tablet. The restaurant, the dishes, the people and the numbers are invented.

**Open it:** https://jinu041.github.io/data-automation-demos/restaurant-dashboard/

## What it does

| Page | In one step | When something goes wrong |
|---|---|---|
| **Orders** | Every ticket has one big button with its next step. The longest wait is on top. | "Can't make it" asks for the reason with one tap. When a dish is sold out, the menu is updated too. |
| **Menu** | Tap a price to change it. One switch marks a dish sold out. | ₱2,450 instead of ₱245 is asked about before it is saved. |
| **Sales** | Today, 7 days or 30 days, next to the same time last week. | The chart is also there as a table. |
| **Staff** | Change a role or switch off a sign-in right in the list. | The last owner cannot be locked out. |

There are no "Are you sure?" windows for daily work. A change shows at once and has an Undo button for eight seconds. When a save fails, the old state comes back with a "Try again" button, and what was typed stays in the form.

The yellow strip at the top is only in the demo. It switches the connection to slow or offline.

## Run it

```
npm install
npm run dev
npm test
npm run build
```

## Connect it to a REST API

Set `VITE_API_URL` in a file called `.env.local`. Every request goes through one function, `api()` in `src/api.ts`, so sign-in headers and error formats are changed in one place. `src/demoServer.ts` shows the paths the pages use and the shape of the answers:

| Request | Used for |
|---|---|
| `GET /orders?state=open` or `finished`, `PATCH /orders/:id` | the board and the list of finished orders |
| `GET /menu`, `POST /menu`, `PATCH /menu/:id` | the menu |
| `GET /sales?range=today`, `week` or `month` | the sales page |
| `GET /staff`, `POST /staff`, `PATCH /staff/:id` | staff accounts |

There is no sign-in page, because that depends on the API. Currency and time zone are at the top of `src/logic.ts`, and the only packages in the built page are React and React DOM.

## What was tested

- `npm test`: prices as people type them, form checks, and that the bars, the totals and the order list agree.
- In headless Edge, 153 checks: every button on every page, undo, a slow and a lost connection, seven widths from 360 to 1920 px, touch targets of at least 44 px, text contrast of at least 4.5:1, and the keyboard.

Not tested: Safari, Firefox, real tablets, screen readers, and a real API.
