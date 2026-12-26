# Accessibility

Deprecify should work for every developer, also for people who use a keyboard alone, a screen reader,
larger text, strong contrast or less movement. If something stops you from finding or fixing a problem in
your code, we count that as a bug.

This page covers the dashboard, the reports, the terminal and [the website](https://deprecify.pages.dev):
what we aim for, what we have tested, what doesn't work well yet, and how to tell us.

## Priorities

Our goal is level AA of the Web Content Accessibility Guidelines (WCAG) 2.2. **That is a goal, not a claim.**
Nobody independent has evaluated Deprecify.

What we put first:

- **Everything works by keyboard.** You can see where you are, and ⌘K or Ctrl+K takes you to any page,
  package, file or problem.
- **Text is easy to read,** in the light and the night colours.
- **Colour is never the only sign.** The words critical, high, medium and low stand beside their colours.
- **There is another way to the same facts.** `deprecify audit` prints the problems as plain text, without
  colours, and charts have a list with the same content.
- **Less movement.** If your computer is set to reduce motion, animations are off.
- **Plain words.** Short sentences, and few technical terms.

## Contributor expectations

If you change what people see or use, please check these before you open a pull request:

1. Go through your change with the keyboard alone: Tab, Shift+Tab, Enter, Escape, and the arrow keys in a
   chart. You should always see where you are.
2. Give each button, field and picture a name that says what it does or shows.
3. Take colours from `src/deprecify/theme/theme.css`, and don't let a colour be the only sign.
4. Look at it 320 pixels wide, and in the night colours.
5. Say in the pull request what you tried, and in which browser. A screenshot helps. If you used a screen
   reader, tell us which one.

The tests in [`tests/test_theme.py`](tests/test_theme.py) run on every pull request. They fail when text has a
contrast below 4.5 to 1, or a severity colour below 3 to 1, in either set of colours. No automatic test covers
the keyboard, names or headings yet, so those need a person.

## Reporting accessibility issues

[Open a bug report](https://github.com/Deprecify-Labs/deprecify/issues/new?template=bug_report.yml) and put
"Accessibility" in the title. If you don't want to write in public, or have no GitHub account, use the email
address on the [Deprecify Labs GitHub page](https://github.com/Deprecify-Labs).

These help us, but send what you have:

- what you wanted to do, and what happened instead
- the page or the command
- your browser and operating system
- the assistive technology or setting you use, if you want to share it

You don't have to send a screenshot or a recording, or tell us about a disability. Please never paste a real
secret key.

### Severity

We choose the level when we read your report. You don't need to.

| Level | What it means | Example |
|---|---|---|
| **Blocker** | You can't finish a task, and there is no other way | *Fix it* can't be started with a keyboard |
| **Serious** | You can finish, but it is hard or needs another way | A chart can't be read, but its list can |
| **Minor** | It is annoying, but doesn't stop you | A button's name is unclear |

### How we respond

- We aim to reply within 5 working days, and to say which level we chose and why.
- If there is another way to do the task, we tell you at once.
- Blockers come before new features. We don't promise a date, because this is a small project.
- The fix is named in the [changelog](CHANGELOG.md). We ask you to try it, if you would like to.

## Ownership and maintenance

The maintainers of Deprecify are responsible for accessibility: they read the reports, decide the order and
keep this page true. They repeat the checks below before each release that changes how the dashboard or the
website looks or works. If somebody else takes over the project, this page goes with it.

Last checked: 25 December 2026, with version 2.0.0.

## Supported environments

| What | Tested | Not tested yet |
|---|---|---|
| **Browser** | Chrome 156 on macOS | Firefox, Safari, and browsers on a real phone |
| **Keyboard** | The Overview and the search | *Fix it* from start to end |
| **Small windows** | Every kind of page on the website, and every page in the dashboard's menu, 320 pixels wide. Nothing scrolls sideways | |
| **Structure** | Names of buttons and links, descriptions of pictures, and headings, on the same pages except Settings | Settings, and reports saved as HTML |
| **Contrast** | Text in the dashboard in light colours. An automatic test covers the main colours of both sets | Forced colours, such as Windows contrast themes |
| **Screen readers and voice control** | | None yet |
| **Terminal** | `audit` and `check` print plain text without colour codes | With a screen reader |

"Not tested" means that we don't know. It may work, and we would like to hear either way.

## Known limitations

- **We haven't used Deprecify with a screen reader.** Names and headings are in place, but we can't promise that
  it is comfortable. The most predictable way today is `deprecify audit` in the terminal.
- **The dashboard's Overview has no main heading,** so jumping between headings starts lower on the page than you
  would expect. The dashboard's other pages have one.
- **The dashboard has no link to skip the menu.** When you open a page from the menu, you are moved to its
  content. ⌘K or Ctrl+K also passes the menu.
- **The code map and the package chart are read one box at a time,** with the arrow keys, and small boxes show
  only a colour. *Files with problems* below the map, and *List* on the Packages page, say the same in words.
- **The dashboard needs JavaScript.** `deprecify audit` shows the problems without a browser.
- **`deprecify --help` draws boxes around its text,** which a screen reader may read aloud. The
  [guide](docs/GUIDE.md#command-reference) has the same commands without boxes.
- **Everything is in English only.**

## Feedback and improvements

Ideas for this page, or for how we work, are welcome: open an issue, or a pull request that changes this file.
If something stops you today, please use [the report above](#reporting-accessibility-issues), so that we see it
first.
