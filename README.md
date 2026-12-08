# LeetCode Solved Problems to PDF

A lightweight Python CLI tool that fetches every problem you have solved (`Accepted`) from your LeetCode account via GraphQL and exports a clean, searchable A4 PDF with summary stats, topic tags, acceptance rates, and clickable problem links.

---

## Features

- **Summary Dashboard**: Displays Total, Easy, Medium, and Hard solved counts at the top of the report.
- **Clickable Problem Links**: Every problem title links directly to `https://leetcode.com/problems/<slug>/`.
- **Rich Metadata**: Includes problem `#`, title, difficulty (color-coded), topic tags, acceptance rate, and `(Premium)` marker when applicable.
- **Filtering & Sorting**: Filter by `--difficulty` (`Easy`, `Medium`, `Hard`) and sort by `number`, `difficulty`, or `title`.
- **Polite Pagination & Retries**: Paginates through your solved problems in batches of 100 with rate-limit (`429`) retry handling.
- **Demo Mode (`--demo`)**: Generate a sample PDF with built-in mock data without logging in.

---

## Quick Start

### 1. Clone the repository

```bash
git clone https://github.com/YashShekhar40/leetcode-solved-to-pdf.git
cd leetcode-solved-to-pdf
```

### 2. Create a virtual environment and install dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\activate         # Windows PowerShell

pip install -r requirements.txt
```

### 3. Test with Demo Mode (no login required)

```bash
python leetcode_solved_to_pdf.py --demo -o demo_solved.pdf
```

---

## Exporting Your Own LeetCode Problems

Because your solved (`AC`) problem status is private to your account, the script authenticates using your browser session cookies (`LEETCODE_SESSION` and `csrftoken`).

### Step 1: Copy your cookies

1. Log in to [leetcode.com](https://leetcode.com) in your browser.
2. Open **DevTools** (`F12` or `Cmd+Option+I` on macOS / `Ctrl+Shift+I` on Windows/Linux).
3. Go to **Application** (Chrome/Edge) or **Storage** (Firefox) -> **Cookies** -> `https://leetcode.com`.
4. Copy the values of:
   - `LEETCODE_SESSION`
   - `csrftoken`

### Step 2: Set environment variables and run

You can copy `.env.example` to `.env` and fill in your values (loaded automatically), or export them in your shell:

**`.env` file:**

```bash
cp .env.example .env
# Edit .env with your LEETCODE_SESSION and LEETCODE_CSRF, then run:
python leetcode_solved_to_pdf.py
```

**macOS / Linux:**

```bash
export LEETCODE_SESSION="your_session_cookie"
export LEETCODE_CSRF="your_csrf_token"
python leetcode_solved_to_pdf.py
```

**Windows (PowerShell):**

```powershell
$env:LEETCODE_SESSION="your_session_cookie"
$env:LEETCODE_CSRF="your_csrf_token"
python leetcode_solved_to_pdf.py
```

> **Security Warning:** Treat `LEETCODE_SESSION` like your password. Never share it, paste it into screenshots, or commit it to Git.

---

## CLI Options

| Flag | Default | Description |
| :--- | :--- | :--- |
| `-o`, `--output` | `leetcode_solved.pdf` | Output PDF file path |
| `--session` | `$LEETCODE_SESSION` | `LEETCODE_SESSION` cookie value |
| `--csrf` | `$LEETCODE_CSRF` | `csrftoken` cookie value |
| `--difficulty` | *(all)* | Filter by `Easy`, `Medium`, or `Hard` |
| `--sort` | `number` | Sort order: `number`, `difficulty`, or `title` |
| `--demo` | `false` | Build a PDF using sample data (no login needed) |

### Examples

```bash
# Default export sorted by problem number
python leetcode_solved_to_pdf.py

# Custom filename
python leetcode_solved_to_pdf.py -o my_leetcode_revision.pdf

# Only Hard problems, sorted by title
python leetcode_solved_to_pdf.py --difficulty Hard --sort title

# All solved problems grouped by difficulty
python leetcode_solved_to_pdf.py --sort difficulty
```

---

## Project Structure

```text
leetcode-solved-to-pdf/
├── leetcode_solved_to_pdf.py         # Main CLI script (GraphQL fetcher + ReportLab PDF generator)
├── requirements.txt                  # Python dependencies (requests, reportlab)
├── examples/
│   └── sample_leetcode_solved.pdf    # Sample PDF generated via --demo
├── .env.example                      # Template for required environment variables
├── .gitignore                        # Ignores .venv, .env, __pycache__, and generated PDFs
├── LICENSE                           # MIT License
└── README.md                         # Documentation
```

---

## Disclaimer

This is an unofficial personal utility that queries LeetCode's GraphQL endpoint using your own authenticated session cookies. Avoid aggressive request rates and keep your session credentials private.

## License

This project is licensed under the [MIT License](LICENSE).
