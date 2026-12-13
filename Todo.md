# Task overview
## To do

- [x] Pull code on server
- [x] Run on server startup
- [x] Run fetch command at interval
- [x] Set correct timezone
- [ ] Rename to Not Too Sweet – nottoosweet?
- [ ] Set up subdomain (`nut-too-sweet.tiktuk.net`) — add DNS A/AAAA record
- [ ] Set up nginx — config in `deploy/nginx.conf`, then certbot for HTTPS
- [x] Make readme with server set up
- [x] Set up dedicated user
- [ ] Set up logging
- [ ] Set up error notification messages

## Fix

- [X] `list_broadcasts` command should output dates in current timezone
- [ ] Also `list_broadcasts_api.py` should output dates in current timezone
- [ ] If a show is cancelled, two broadcasts are in the same slot:

        === Friday, January 24, 2025 ===
        07:00-09:00 | 1 | THE EARLY BIRD SHOW W/ JACK ROLLO
        07:00-09:00 | 1 | Dust To Dust - The NTS Guide To Ambient Americana Vol 2
