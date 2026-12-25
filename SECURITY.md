# Security policy

Please **do not** open a public issue for security problems.

Report vulnerabilities privately through GitHub: go to the **Security** tab of this repository and choose **Report a vulnerability**. We aim to reply within 3 working days.

## Which versions get fixes

| Version | Security fixes |
|---|---|
| 2.x | Yes, in the newest release. Upgrade with `pipx upgrade deprecify` or `uv tool upgrade deprecify` |
| 1.x and older | No. Move to version 2: [nothing that 1.0 promised has changed](docs/GUIDE.md#coming-from-version-1) |

## What Deprecify downloads

`deprecify audit` and the dashboard download a list of known security problems once a day, from a
release of this repository. The request says nothing about you or your code, and the file is only used
when its SHA-256 is right. The [guide](docs/GUIDE.md#security-problems) says how to turn it off.

They also ask PyPI, npm and Maven Central for the newest version and the licence of each public
package, by name, as a package manager does. When you compare two versions of a package, both are read in
memory and never run. `--offline` and the dashboard's Settings turn all of this off.

A harmful package can be made to hurt whoever reads it. So packages are read up to a fixed size, a
broken one is passed over, and nothing from inside them is written to your disk.

## Secret keys it finds

When Deprecify finds a key in your code, it shows only the first letters, which every key of that kind
shares. The full key isn't in the dashboard, a report, a log, the saved history, an answer to an
assistant, or the text for a pull request. It never tries a key out.

## What Fix it runs

**Fix it** in the dashboard, and `deprecify migrate --verify`, install your project and run its own
tests. They do it in a container with no access to your files, keys or environment, and the tests have
no internet. When a lockfile comes back from the container, a link in its place isn't followed. Saving a
fix adds one new branch to your repository. It changes no file, no other branch and nothing on GitHub.

Fix it runs your own Git in the folder, as an editor does, with its hooks turned off. Git can also run
commands that are named in the folder's own `.git/config`, such as filters. A project that you cloned
has none that you didn't add. If somebody sent you a project as an archive with a `.git` folder inside,
clone it from its source instead.
