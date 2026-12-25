"""`deprecify ui`: a dashboard on your own machine, for one repository.

* `state`:   the latest audit (deprecify/audit), run again in the background when asked
* `saved`:   a report saved as JSON, shown the same way, where nothing can change
* `server`:  the web app: token check, security headers, and the page's few routes
* `actions`: what the page can change: ignored problems, folders to skip, settings
* `snippet`: the code around a place the audit reported, and nothing else
* `assets`:  the page's own files, listed when the server starts
* `serve`:   picks a port on 127.0.0.1, starts the server and opens the browser
* `static`:  the page itself, plain HTML, CSS and JavaScript, with no build step and
  nothing fetched from the web
"""
