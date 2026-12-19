# Third-Party Notices

wallhaven-gallery itself is licensed under the MIT License; see `LICENSE.txt`.
The components below remain under their own licenses. This file summarizes them
for the release packages; the full license texts are included in each package's
distribution metadata (or in the upstream project linked below).

## Components bundled in the portable release

| Component | License | License text in package |
|---|---|---|
| Python 3.10 runtime (python-build-standalone) | Python Software Foundation License Version 2 | `python/LICENSE.txt` |
| Pillow | MIT-CMU (HPND) | `python/Lib/site-packages/pillow-*.dist-info/licenses/LICENSE` |
| requests | Apache-2.0 | `python/Lib/site-packages/requests-*.dist-info/licenses/LICENSE` and `NOTICE` |
| urllib3 | MIT | `python/Lib/site-packages/urllib3-*.dist-info/licenses/LICENSE.txt` |
| certifi | MPL-2.0 | `python/Lib/site-packages/certifi-*.dist-info/licenses/LICENSE` |
| charset-normalizer | MIT | `python/Lib/site-packages/charset_normalizer-*.dist-info/licenses/LICENSE` |
| idna | BSD-3-Clause | `python/Lib/site-packages/idna-*.dist-info/licenses/LICENSE.md` |
| websocket-client | Apache-2.0 | `python/Lib/site-packages/websocket_client-*.dist-info/licenses/LICENSE` |

Apache-2.0 license texts are also available at
<https://www.apache.org/licenses/LICENSE-2.0>. MPL-2.0 is available at
<https://www.mozilla.org/MPL/2.0/>. The Python License is available at
<https://docs.python.org/3/license.html>.

## Components required by the slim release

The slim zip does not bundle these dependencies. Running it requires Python
3.10+ and the packages listed in `requirements.txt` (Pillow, requests, and
websocket-client, plus their transitive dependencies), installed on the user's
machine under their own licenses.

## Optional repository-only tools

The repository also contains `src/danbooru/fetch.py` and `src/bilibili/` scripts
that are not included in the gallery release archives. `src/danbooru/fetch.py`
invokes `gallery-dl` (GPL-2.0) as a separate command-line program when used; it
is not bundled with the gallery application.

Wallhaven images, thumbnails, and other content downloaded by the user remain
subject to the source site's terms and the respective copyright holders' rights.
They are not part of this project's license.
