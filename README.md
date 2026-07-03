# 🔐 SecureVault — Password Manager

A production-ready, fully encrypted password manager built with Python.

---

## Table of Contents

1. [Introduction](#introduction)
2. [Objectives](#objectives)
3. [System Architecture](#system-architecture)
4. [Project Structure](#project-structure)
5. [Database Schema](#database-schema)
6. [Encryption Methodology](#encryption-methodology)
7. [Authentication Flow](#authentication-flow)
8. [Security Considerations](#security-considerations)
9. [Features Implemented](#features-implemented)
10. [Installation & Setup](#installation--setup)
11. [Running the Application](#running-the-application)
12. [Usage Guide](#usage-guide)
13. [Future Enhancements](#future-enhancements)

---

## Introduction

SecureVault is a desktop password manager that stores, retrieves, and manages
credentials securely on the local machine. All stored passwords are encrypted
using AES-128 (Fernet) and the master password is never written to disk —
only a PBKDF2-HMAC-SHA256 hash of it is persisted.

The application is built with:

- **Python 3.11+** — language
- **CustomTkinter** — modern dark-themed GUI
- **cryptography (Fernet / PBKDF2)** — encryption & key derivation
- **SQLite** — local credential storage
- **secrets** — cryptographically secure password generation
- **pyperclip** — clipboard integration

---

## Objectives

| # | Objective |
|---|-----------|
| 1 | Store credentials locally with AES-128 encryption |
| 2 | Authenticate with a master password (PBKDF2-HMAC-SHA256) |
| 3 | Full CRUD for saved credentials |
| 4 | Cryptographically secure password generation |
| 5 | Password strength analysis |
| 6 | Clipboard copy with auto-clear |
| 7 | Encrypted backup export / import |
| 8 | Modern dark-themed GUI |

---

## System Architecture

```
User
 │
 ▼
LoginWindow           ← first-time vault setup OR login
 │ on_login_success(enc_manager)
 ▼
Dashboard             ← main CRUD interface
 ├── PasswordGenerator popup
 ├── BackupManager
 ├── DatabaseManager   ← SQLite operations (parameterised queries)
 └── EncryptionManager ← Fernet encrypt / decrypt
```

### Module responsibilities

| Module | Responsibility |
|--------|---------------|
| `main.py` | Bootstrap, window management, screen transitions |
| `gui/login_window.py` | Master password setup & verification UI |
| `gui/dashboard.py` | Credential CRUD, search, copy, backup UI |
| `gui/generator_window.py` | Password generator & strength popup |
| `database/database_manager.py` | SQLite CRUD, parameterised queries |
| `security/authentication.py` | PBKDF2 hash / verify |
| `security/encryption.py` | Key derivation + Fernet encrypt / decrypt |
| `security/password_generator.py` | `secrets`-based generation + strength analysis |
| `backup/backup_manager.py` | JSON export / import (passwords remain encrypted) |
| `utils/validators.py` | Input validation helpers |

---

## Project Structure

```
password_manager/
│
├── main.py                         ← Entry point
│
├── gui/
│   ├── __init__.py
│   ├── login_window.py             ← Login / vault-setup screen
│   ├── dashboard.py                ← Main CRUD dashboard
│   └── generator_window.py         ← Password generator popup
│
├── database/
│   ├── __init__.py
│   └── database_manager.py         ← SQLite operations
│
├── security/
│   ├── __init__.py
│   ├── authentication.py           ← PBKDF2 hash/verify
│   ├── encryption.py               ← Fernet AES encryption
│   └── password_generator.py       ← Secure generator + strength
│
├── backup/
│   ├── __init__.py
│   └── backup_manager.py           ← Export / import encrypted JSON
│
├── utils/
│   ├── __init__.py
│   └── validators.py               ← Input validation
│
├── assets/                         ← (icons, images — future)
├── database.db                     ← Auto-created on first run
├── requirements.txt
└── README.md
```

---

## Database Schema

### Table: `users`

| Column | Type | Notes |
|--------|------|-------|
| `id` | INTEGER PK | Auto-increment |
| `master_hash` | TEXT | `<salt_hex>:<pbkdf2_hex>` |
| `encryption_salt` | TEXT | Hex-encoded 16-byte salt for Fernet key |
| `created_at` | TIMESTAMP | Auto |

### Table: `credentials`

| Column | Type | Notes |
|--------|------|-------|
| `id` | INTEGER PK | Auto-increment |
| `website` | TEXT | Website / application name |
| `username` | TEXT | Username or email |
| `encrypted_password` | TEXT | Fernet-encrypted ciphertext |
| `notes` | TEXT | Optional free text |
| `created_at` | TIMESTAMP | Auto |
| `updated_at` | TIMESTAMP | Updated on CRUD |

---

## Encryption Methodology

### Key derivation (PBKDF2-HMAC-SHA256)

```
master_password  ──►  PBKDF2-HMAC-SHA256
                          salt    : 16 bytes random  (stored in DB as hex)
                          iters   : 390,000          (NIST 2024 guidance)
                          dklen   : 32 bytes
                       ──► raw 256-bit key
                       ──► base64url-encode
                       ──► Fernet key
```

### Password encryption (Fernet / AES-128-CBC + HMAC-SHA256)

```
plaintext_password  ──►  Fernet.encrypt()
                              AES-128-CBC  (128-bit key from first half)
                              HMAC-SHA256  (128-bit key from second half)
                          ──► authenticated ciphertext token (base64url)
                          ──► stored in DB
```

Decryption is only possible with the correct Fernet key (derived from the
correct master password).  The key lives only in memory during an unlocked
session and is wiped on logout.

### Master password storage

```
master_password  ──►  PBKDF2-HMAC-SHA256
                          salt    : 32 bytes random
                          iters   : 390,000
                          dklen   : 32 bytes
                       ──► stored as "<salt_hex>:<hash_hex>"
```

The raw master password is **never** written to disk.

---

## Authentication Flow

```
First run:
  User enters master password
    │
    ├─► Validate (≥ 8 chars)
    ├─► hash_master_password()   → PBKDF2 hash   → saved to users table
    ├─► EncryptionManager.initialize()  → derive Fernet key
    │                                   → save encryption_salt to DB
    └─► Show Dashboard

Subsequent logins:
  User enters master password
    │
    ├─► Load master_hash from DB
    ├─► verify_master_password() using hmac.compare_digest  (timing-safe)
    ├─► Load encryption_salt from DB
    ├─► EncryptionManager.initialize(password, salt) → re-derive Fernet key
    └─► Show Dashboard

Logout:
  EncryptionManager.clear()  → wipes Fernet key from memory
```

---

## Security Considerations

| Concern | Mitigation |
|---------|-----------|
| Master password storage | PBKDF2-HMAC-SHA256, 390 000 iterations, 32-byte random salt |
| Timing attacks on login | `hmac.compare_digest()` for constant-time comparison |
| Credential passwords | AES-128-CBC (Fernet) with HMAC-SHA256 authentication |
| No hardcoded keys | Key derived at runtime from master password; never stored |
| SQL injection | Parameterised queries throughout `DatabaseManager` |
| Clipboard exposure | Auto-clears clipboard after 30 seconds |
| Password visibility | Hidden by default; optional reveal with toggle |
| Backup security | Passwords exported as-is (still encrypted); no plaintext |
| Memory | `EncryptionManager.clear()` wipes key on logout |
| Password generation | `secrets` module (CSPRNG backed by OS entropy) |

---

## Features Implemented

- [x] Master password vault creation & login
- [x] PBKDF2-HMAC-SHA256 master password hashing
- [x] Fernet (AES-128) credential encryption
- [x] Add / View / Update / Delete credentials
- [x] Searchable credential table (website + username)
- [x] One-click copy to clipboard (auto-clears after 30 s)
- [x] Timed password reveal popup (auto-closes after 15 s)
- [x] Password generator (length 6–64, 4 character classes)
- [x] Password strength indicator (Weak / Moderate / Strong / Very Strong)
- [x] In-form strength bar updates as you type
- [x] Encrypted JSON backup export
- [x] Encrypted JSON backup import / merge
- [x] Modern dark-themed GUI (CustomTkinter)
- [x] Logout (wipes decryption key from memory)
- [x] Input validation on all fields
- [x] SQLite WAL mode for reliability
- [x] Comprehensive logging

---

## Installation & Setup

### Prerequisites

- Python 3.11 or newer
- pip

### 1. Clone / download

```bash
git clone https://github.com/Roshann002/upskillcampus.git
cd securevault/password_manager
```

Or simply place the `password_manager/` folder anywhere on your machine.

### 2. (Recommended) Create a virtual environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

Dependencies installed:

| Package | Purpose |
|---------|---------|
| `cryptography` | Fernet encryption, PBKDF2 key derivation |
| `bcrypt` | Alternative hashing (available for extension) |
| `customtkinter` | Modern dark-themed Tkinter widgets |
| `pyperclip` | Cross-platform clipboard access |

---

## Running the Application

```bash
cd password_manager
python main.py
```

On first launch:
1. The SQLite database (`database.db`) is created automatically.
2. You are prompted to **create** a master password.
3. Store your master password somewhere safe — it **cannot be recovered**.

---

## Usage Guide

### Adding a credential

1. Fill in **Website**, **Username**, and **Password** in the right panel.
2. Optionally add **Notes**.
3. Click **➕ Add**.

### Using the password generator

- Click **🔑 Generator** in the toolbar to open the standalone generator.
- Or click the **🔑** button next to the password field to generate directly into the form.
- Adjust length (6–64) and character classes with the checkboxes.
- The strength bar updates in real time.
- Click **✔ Use** to paste the generated password into the form.

### Updating a credential

1. Click a row in the table to select it.
2. Modify the fields (leave **Password** blank to keep the existing password).
3. Click **✏ Update**.

### Copying a password

1. Select a credential in the table.
2. Click **⧉ Copy Password**.
3. The password is copied to the clipboard and auto-cleared after **30 seconds**.

### Viewing a password

1. Select a credential and click **👁 View Password** (or double-click the row).
2. A popup displays the decrypted password for **15 seconds**, then auto-closes.

### Backup & Restore

- **↑ Export** — saves all credentials to a JSON file.
  Passwords remain encrypted; no plaintext is written to disk.
- **↓ Import** — merges credentials from a previously exported backup.

### Locking the vault

Click **⏻ Lock** to return to the login screen.
The decryption key is wiped from memory immediately.

---

## Future Enhancements

| Enhancement | Description |
|-------------|-------------|
| Password history | Track previous passwords per credential |
| Two-factor unlock | TOTP (e.g., Google Authenticator) as second factor |
| Breach detection | Check passwords against Have I Been Pwned API |
| Browser extension | Auto-fill credentials in browsers |
| Cloud sync | Optional end-to-end encrypted sync (e.g., via S3) |
| Password categories | Tag credentials by category (work, social, finance…) |
| Auto-lock timeout | Lock after N minutes of inactivity |
| Argon2id | Upgrade KDF to Argon2id (memory-hard) |
| Import from CSV | Import from Chrome / Firefox / Bitwarden exports |
| Audit log | Record login attempts and credential accesses |
