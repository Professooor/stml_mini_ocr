# Document Automation (mini)

Upload a PDF of invoices, turn its pages into pictures, read them with PaddleOCR, review and correct
the fields and line items, and post a saved invoice to the Oracle tables `AP_INV_SCAN_H` and
`AP_INV_SCAN_L` (made once with `deploy/database/create_invoice_tables.sql`).

## What it does, step by step

1. **Upload** a PDF (up to 20 MB). Only PDF files can be turned into page pictures.
2. **Convert** every page to a PNG picture (200 to 600 DPI).
3. **OCR** runs in one background thread; the page shows the progress.
4. **Extraction**: 18 header fields and the line items of the table are read with simple rules.
5. **Review**: the user corrects the values and line items, then saves (`draft` or `saved`).
6. **Post to matching**: a saved invoice goes to the two tables in one transaction. After that it is read-only.
7. **Matching and Transfer to EBS**: the user chooses the EBS values (supplier, site, PO, receipt) and sends
   the invoice to Oracle Payables. A sent invoice is read-only. This needs `deploy/database/stm_inv_scan_ebs_post.sql`,
   run once in the database (follow the steps at the top of that file).

One page is one invoice. Line items are read with simple rules: on harder bills about one row in four can be
read wrong, so check the line items table on the review page before posting.

## Folders

| Folder / file | What it holds |
|---|---|
| `app/` | the code (`api/` = web addresses, `services/` = the work, `templates/` + `static/` = the pages) |
| `models/` | the two PP-OCRv6 ONNX models (copied from the main project, already prepared) |
| `storage/` | uploaded documents, pictures, OCR results and `invoice_data.json` (back this folder up) |
| `logs/app.log` | the app's messages (5 files of 5 MB, the oldest is removed) |
| `.env` | secrets and values of this machine: never share it |
| `.env.example` | the same names with empty secrets: a template for `.env` |
| `tests/` | `pytest` tests |
| `deploy/` | Oracle Client network settings, the Linux bundle script and the Oracle Linux 7.9 files (Python build, check script, systemd service) |

## Run on Windows (development)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements-dev.txt -c constraints.txt
Copy-Item .env.example .env          # then fill in the values
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe main.py   # http://127.0.0.1:8001
```

## Install on Oracle Linux 7.9 (production)

Checked on Windows (not yet run on a real Oracle Linux 7.9 server):
all 91 packages have Linux wheels for Python 3.11 and glibc 2.17, and none needs a newer glibc / libstdc++
than Oracle Linux 7.9 has (`D:\PaddleOCR\scripts\check_linux_wheels.py`, 0 above the limit).

### On Windows: make the bundle

```powershell
powershell -ExecutionPolicy Bypass -File deploy\make_linux_bundle.ps1
```

Result: `dist\mini_docauto.tar.gz` (about 210 MB) = the project + `wheels-linux/` (every package), so the server
needs no internet for pip. Your Windows `.env`, `storage`, `logs`, `backup` and `.venv` are NOT in it.
Copy it to the server with WinSCP or `scp` (for example to `/tmp`).

### On the server (as root, or with sudo)

```bash
# 1. System packages
#    OpenCV (used by PaddleOCR) needs libGL, libSM, libICE, libXext; the Instant Client needs libaio.
yum install -y mesa-libGL libSM libICE libXext libaio
#    Thick mode only: Oracle Instant Client 19 from Oracle's yum repository. The RPM runs ldconfig,
#    which is how the app finds it on Linux (ORACLE_CLIENT_LIB_DIR only switches Thick mode on).
yum install -y oracle-release-el7
yum list 'oracle-instantclient19*-basic'               # shows the 19.x versions the repository has
yum install -y oracle-instantclient19.<newest>-basic  # the newest name from the list above

# 2. Python 3.11.9 (Oracle Linux 7.9 has no package for it) -> /opt/python-3.11.9/bin/python3.11
tar -xzf /tmp/mini_docauto.tar.gz -C /tmp
bash /tmp/mini_docauto/deploy/oracle-linux-7.9/install_python_3.11.9.sh

# 3. A user for the service, and the project in /opt/mini_docauto
useradd --system --home /opt/mini_docauto docauto
mv /tmp/mini_docauto /opt/mini_docauto
chown -R docauto:docauto /opt/mini_docauto
cd /opt/mini_docauto

# 4. Virtual environment and packages, from the bundle (no internet)
sudo -u docauto /opt/python-3.11.9/bin/python3.11 -m venv .venv
sudo -u docauto .venv/bin/python -m pip install --no-index --find-links wheels-linux \
     --only-binary=:all: -r requirements-dev.txt -c constraints.txt
sudo -u docauto .venv/bin/python -m pip check

# 5. Settings
sudo -u docauto cp .env.example .env
chmod 600 .env
sudo -u docauto vi .env
#    APP_HOST=0.0.0.0 only if other computers must reach it (then: firewall-cmd --add-port=8001/tcp --permanent; firewall-cmd --reload)
#    ORACLE_ENABLED=true, ORACLE_USER, ORACLE_PASSWORD, ORACLE_DSN, ORACLE_SCHEMA
#    ORACLE_CLIENT_LIB_DIR: empty = Thin mode; any folder (e.g. /usr/lib/oracle/19.28/client64/lib) = Thick mode
#    BUYER_TAX_NUMBERS = our own NTN and STRN (comma separated), so they are never read as the supplier's

# 6. Checks
sudo -u docauto .venv/bin/python scripts/check_oracle_connection.py      # read-only: SELECT from DUAL
sudo -u docauto bash deploy/oracle-linux-7.9/verify_installation.sh      # PASS / FAIL list, runs pytest

# 7. Service
cp deploy/oracle-linux-7.9/mini-docauto.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now mini-docauto
curl http://127.0.0.1:8001/api/health
journalctl -u mini-docauto -f                                             # live messages
```

### If something goes wrong

| Message | Cause and fix |
|---|---|
| `libGL.so.1: cannot open shared object file` | step 1: `yum install -y mesa-libGL libSM libICE libXext` |
| `DPI-1047: Cannot locate a 64-bit Oracle Client library` | Thick mode without Instant Client in ldconfig: install the RPM (step 1), or empty `ORACLE_CLIENT_LIB_DIR` for Thin mode |
| `DPY-3015` / `DPY-3001` (Thin mode) | the database needs a feature of Thick mode (for example native network encryption): use Thick mode |
| `No matching distribution found` during pip | a wheel is missing from `wheels-linux/`: make the bundle again on Windows |
| `GLIBC_2.xx not found` | a pin was changed: keep the versions of `constraints.txt` (check new wheels with `check_linux_wheels.py`) |
| `Permission denied` in storage or logs | `chown -R docauto:docauto /opt/mini_docauto` |
| page does not open from another computer | `APP_HOST=0.0.0.0` in `.env` and open the port in firewalld |

Do not change the pins in `constraints.txt` without checking the Linux wheels first: newer PyMuPDF, Pillow,
ONNX Runtime or NumPy wheels need glibc 2.28 and do not run on Oracle Linux 7.9.

## Rules for production

- **One process only.** Do not run two copies on the same `storage` folder.
- **Login.** Users log in with their Oracle EBS username and choose a responsibility. Every user sees all documents.
- **The database.** The app only INSERTs into `AP_INV_SCAN_H` and `AP_INV_SCAN_L`; it never
  creates or changes tables. `CREATED_BY` is the EBS `USER_ID` of the logged-in user.
  A posted invoice cannot be changed, read again, converted again or deleted in the app.
- **Backups.** Back up `storage/` (it is the app's record of what was read, corrected and posted).
- **Logs.** `logs/app.log`; every successful post is written there with its `SC_ID`.
