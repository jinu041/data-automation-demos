# WordPress site for a VR venue (sample)

**Live demo:** https://playground.wordpress.net/?blueprint-url=https://raw.githubusercontent.com/jinu041/data-automation-demos/main/wordpress-vr-venue/blueprint.json

![Home page on a desktop browser](portfolio/1-home.jpg)

An eight-page website for a made-up VR venue, Gatefall VR, built as one WordPress block theme. The link opens it in WordPress Playground, the official WordPress that runs in the browser: no install, no account. You are logged in as admin, so you can click "Edit Page" and change a text or a picture yourself.

## One file, and the pages are there

`gatefall.zip` is the whole site. In WordPress: Appearance → Themes → Add → Upload, choose the file, activate. The theme then creates the pages, puts the pictures into the media library and sets the home page. A page that already exists at the same address is left alone, and nothing is created twice.

No page builder, no plugins, no paid theme. Everything is made of WordPress' own blocks.

## Pages

| Page | What it shows |
|---|---|
| Home | Big picture with "Book now", the price and age line, six games, parties, the first visit in three steps |
| Games | Every game with one line of text, players, minutes and age |
| One page per game | Picture, players, minutes, age, difficulty, what you do, what to know, three more games |
| Prices | Weekday and weekend prices, what is included, what happens if plans change |
| Parties | Three packages with price and group size, and how to book |
| How it works | The visit step by step, what to wear, who can play |
| FAQ | Eight questions that open on click |
| Contact | Phone, opening hours, a drawn map and the way there |

## Adding a game

1. Pages → Add Page, pick the "Game page" layout.
2. Type the players, minutes, age and difficulty. Set the featured image and choose "Games" as the parent page.
3. Publish. The game shows up on the Games page by itself.

The players, minutes and age are typed once, on the game's page. The cards on the home page and the Games page read the same fields, so the two can't say different things.

## Files

| File | What it is |
|---|---|
| `gatefall.zip` | The theme, ready to upload |
| `theme/gatefall/` | The same theme as readable files: `functions.php` (fields, page creation), `theme.json` (colors, fonts, sizes), `style.css`, `pages/` (the text of every page), `patterns/`, `templates/`, `parts/` |
| `blueprint.json` | What the live link does: upload the theme, set the site title, remove WordPress' sample page, log in |
| `portfolio/` | Pictures from the browser tests |

The six game scenes, the map and the two group pictures were made for this sample, so there are no photo licences to renew. The font is Geist (SIL Open Font License, included). The venue, its games, prices and address are made up.

## What was tested, and how

Tested in December 2026 on the WordPress version Playground serves as "latest" (7.1), PHP 8.3, in Microsoft Edge without a window, with `WP_DEBUG` on:

- Uploading the file and switching it on creates 13 pages (7 plus one per game). All 459 blocks pass WordPress' own block validation.
- Every internal link opens, every picture loads, and the home page asks no outside server for anything.
- Players changed by clicking the text on a game's page and typing: the card on the Games page and the card on the home page show the new text.
- A new page made from the "Game page" layout under "Games" shows up on the Games page.
- A page called "FAQ" that existed before the theme was switched on keeps its old text.
- No PHP warnings or notices in the debug log.
- Pages looked at 1440 and 390 pixels wide, with no sideways scrolling.

## Good to know

- "Book now" leads to the Contact page here. On a real site it goes to your phone number or your booking page: it is one link in the header and one per page.
- There is no form and no payment in this sample.
