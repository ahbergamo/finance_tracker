# Third-party libraries

Pages load these from the app instead of from outside CDNs. That way FRacker loads entirely
from your own network, works when the internet is down, and doesn't wait on outside sites.

| Library | Version | License | Source |
|---------|---------|---------|--------|
| Bootstrap (CSS and JS bundle) | 5.3.0 | MIT | `https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/` |
| Bootstrap Icons | 1.10.5 | MIT | `https://cdn.jsdelivr.net/npm/bootstrap-icons@1.10.5/font/` |
| Chart.js (UMD build) | 4.6.3 | MIT | `https://cdn.jsdelivr.net/npm/chart.js@4.6.3/dist/chart.umd.min.js` |
| SortableJS | 1.15.0 | MIT | `https://cdn.jsdelivr.net/npm/sortablejs@1.15.0/Sortable.min.js` |

Each folder holds the unchanged files and the library's license.

Browsers may cache anything in this folder for a year (see `FRackerFlask` in `app/__init__.py`).
To upgrade a library, put the new version in a new folder named with its version, update the
links in the templates, and delete the old folder. Never change files in place, or browsers
will keep using the old copy.
