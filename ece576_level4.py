import hashlib
import random
import sys
import time

# Fix Windows terminal crashes caused by emojis and special characters
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Default slow hash cost parameters
DEFAULT_SCRYPT_EXP = 14           # N = 2**14 = 16,384
SCRYPT_N = 2**DEFAULT_SCRYPT_EXP
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32

PBKDF2_ITERS = 600_000  # OWASP-recommended PBKDF2-HMAC-SHA256 iterations
PBKDF2_DKLEN = 32

# Default theoretical parameters for bcrypt and Argon2id (anchored at ~4.0 guesses/sec on 1 CPU core)
DEFAULT_BCRYPT_ROUNDS = 12
DEFAULT_ARGON2_MEM = 64  # MiB
DEFAULT_ARGON2_TIME = 3  # iterations

# Theoretical reference speeds (guesses/sec) for standard OWASP cost parameters
THEORETICAL_REF = [
    ("Salted SHA-256 (Level 3)",  500_000, 20_000_000_000),
    ("PBKDF2-SHA256 (600k)",            5,          2_500),
    ("bcrypt (cost=12)",                4,            180),
    ("scrypt (N=32768, r=8, p=1)",     10,            150),
    ("Argon2id (64MiB, t=3)",           4,            100),
]

def slow_hash(algo, salt, password, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P, iterations=PBKDF2_ITERS):
    """Computes a deliberately slow hash using either scrypt or PBKDF2-HMAC-SHA256."""
    if algo == "scrypt":
        # Dynamically scale maxmem so OpenSSL does not hit its default 32 MiB cap
        needed_mem = 128 * n * r
        maxmem = max(64 * 1024 * 1024, needed_mem * 2)
        return hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt.encode("utf-8"),
            n=n,
            r=r,
            p=p,
            maxmem=maxmem,
            dklen=SCRYPT_DKLEN
        ).hex()
    elif algo == "pbkdf2":
        return hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            iterations,
            dklen=PBKDF2_DKLEN
        ).hex()
    raise ValueError(f"Unsupported slow algorithm: {algo}")

def fast_hash(salt, password):
    """Computes a fast salted SHA-256 hash (Level 3 style) for benchmark comparison."""
    return hashlib.sha256((salt + password).encode("utf-8")).hexdigest()

def theoretical_bcrypt_rate(rounds):
    """Estimates single-CPU bcrypt guesses/sec anchored at rounds=12 (~4.0/s)."""
    return 4.0 * (2 ** (DEFAULT_BCRYPT_ROUNDS - rounds))

def theoretical_argon2_rate(mem_mib, time_cost):
    """Estimates single-CPU Argon2id guesses/sec anchored at 64 MiB, t=3 (~4.0/s)."""
    return 4.0 * (DEFAULT_ARGON2_MEM / mem_mib) * (DEFAULT_ARGON2_TIME / time_cost)

def format_duration(seconds):
    """Formats a duration in seconds into a human-readable string."""
    if seconds < 0.001:
        return f"{seconds * 1_000_000:.1f} microseconds"
    elif seconds < 1:
        return f"{seconds * 1000:.2f} ms"
    elif seconds < 60:
        return f"{seconds:.2f} seconds"
    elif seconds < 3600:
        return f"{seconds / 60:.2f} minutes"
    elif seconds < 86400:
        return f"{seconds / 3600:.2f} hours"
    elif seconds < 31536000:
        return f"{seconds / 86400:.2f} days"
    else:
        return f"{seconds / 31536000:.2f} years"

def format_size_label(n):
    """Formats a dictionary size like 10_000_000 into '10M' for compact table headers."""
    for unit, div in [("T", 1_000_000_000_000), ("B", 1_000_000_000), ("M", 1_000_000), ("K", 1_000)]:
        if n >= div and n % div == 0:
            return f"{n // div}{unit}"
        elif n >= div:
            return f"{n / div:.1f}{unit}"
    return str(n)

def parse_dict_size(size_str):
    """Parses dictionary size inputs like '10M', '1B', '500k', or '10000000'."""
    s = size_str.strip().lower().replace(",", "")
    multipliers = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000, "t": 1_000_000_000_000}
    if s and s[-1] in multipliers:
        return int(float(s[:-1]) * multipliers[s[-1]])
    return int(float(s))

def prompt_int_in_range(prompt_text, default_val, min_val, max_val):
    """Prompts for an integer within [min_val, max_val], returning default_val on blank input."""
    while True:
        raw = input(prompt_text).strip().replace(",", "")
        if raw == "":
            return default_val
        try:
            val = int(raw)
            if min_val <= val <= max_val:
                return val
            print(f"    [X] Please enter a number between {min_val:,} and {max_val:,} (or press Enter for {default_val:,}).")
        except ValueError:
            print(f"    [X] Invalid number. Enter an integer between {min_val:,} and {max_val:,}.")

def clear_screen():
    print("\n" + "=" * 60 + "\n", flush=True)

def print_briefing():
    """Explains slow password hashing and the cost factors of PBKDF2, scrypt, bcrypt, and Argon2id."""
    print("\n" + "=" * 105)
    print("  CONCEPT BRIEFING: SLOW PASSWORD HASHING & COST FACTORS")
    print("=" * 105)
    print("  WHY WEREN'T SALTS ALONE ENOUGH?")
    print("  In Level 3, unique salts stopped rainbow tables, but fast hashes (MD5, SHA-256) can")
    print("  still be computed millions of times per second. An attacker with a leaked database")
    print("  can simply brute-force or dictionary-attack each user's salted hash at high speed.")
    print("")
    print("  COST FACTORS EXPLAINED (ALL 4 MODERN ALGORITHMS):")
    print("  1. PBKDF2-SHA256 (Built-in | CPU-hard)")
    print("     * Cost factor: 'iterations' (e.g., 600,000). Repeats HMAC-SHA256 that many times.")
    print("     * Doubling iterations doubles CPU time, but uses almost no RAM (weaker vs. GPUs).")
    print("  2. scrypt (Built-in | CPU-hard & Memory-hard)")
    print("     * Cost factors: 'N' (CPU + RAM, must be a power of 2 like 2^14), 'r' (block size,")
    print("       usually 8), and 'p' (parallelization, multiplies CPU time without extra RAM).")
    print("     * RAM used per hash = 128 * N * r bytes (e.g., N=2^14, r=8 uses 16 MiB RAM).")
    print("  3. bcrypt (Industry classic | CPU-hard, small fixed RAM)")
    print("     * Cost factor: 'rounds' / work factor (typically 10-14; OWASP recommends >=12).")
    print("     * Exponential scaling: each +1 to rounds DOUBLES the hashing time (2^rounds).")
    print("  4. Argon2id (OWASP #1 standard | CPU-hard & Memory-hard)")
    print("     * Cost factors: 'm' (memory in MiB, e.g., 64 MiB), 't' (time/iterations, e.g., 3),")
    print("       and 'p' (parallelism/threads). Strongly resists both GPU and ASIC cracking.")
    print("")
    print("  WHY DOES IT WORK?")
    print("  * Legitimate Login (1 hash): Adding ~0.05 to 0.3 seconds to a single login is")
    print("    barely noticeable to a real user.")
    print("  * Offline Attack (millions of hashes): Multiplying that tiny delay across a")
    print("    10-million-word dictionary turns seconds into days, months, or years.")
    print("=" * 105)

def print_database(db_data, recovered):
    """Displays each user's scrypt and PBKDF2 hashes side by side."""
    print("\n" + "=" * 105)
    print("  STOLEN DATABASE LEAK (SlowHash Corp - scrypt vs. PBKDF2 Side by Side)")
    print("=" * 105)
    print(f"  {'USER':<8} | {'SALT':<8} | {f'SCRYPT (N={SCRYPT_N})':<23} | {f'PBKDF2 ({PBKDF2_ITERS // 1000}k)':<23} | {'STATUS'}")
    print("-" * 105)
    for user, info in db_data.items():
        status = "[CRACKED]" if user in recovered else info["clue"]
        scrypt_short = info["scrypt_hash"][:20] + "..."
        pbkdf2_short = info["pbkdf2_hash"][:20] + "..."
        print(f"  {user:<8} | {info['salt']:<8} | {scrypt_short:<23} | {pbkdf2_short:<23} | {status}")
    print("-" * 105)

def print_wordlist(candidate_wordlist):
    """Displays the small game-sized candidate password wordlist."""
    print("\n--- GAME-SIZED CANDIDATE WORDLIST (12 WORDS) ---")
    print(", ".join(candidate_wordlist))
    print("-" * 48)

def print_instructions():
    """Displays the game instructions and available commands."""
    print("\n" + "=" * 105)
    print("  HOW TO PLAY")
    print("=" * 105)
    print("  1. Run 'attack <username>' (e.g., attack alice) to attack BOTH scrypt and PBKDF2.")
    print("     You can customize live scrypt (N, p) and PBKDF2 (iterations), plus theoretical")
    print("     bcrypt (rounds) and Argon2id (memory, time) to see how cost factors affect speed.")
    print("  2. Run 'benchmark' to measure live speeds (SHA-256, PBKDF2, scrypt) and view the")
    print("     theoretical reference table including bcrypt and Argon2id.")
    print("  3. Run 'compare <size>' (e.g., compare 10M or compare 1B) to see theoretical crack")
    print("     times across all 5 algorithms for any dictionary size.")
    print("  4. Submit any cracked password as 'username:password' (e.g., alice:password123).")
    print("  5. To beat Level 4: recover at least 1 weak password, run 'benchmark', and type")
    print("     'report' to submit your measured slowdown and brief explanation.")
    print("\n[Available Commands]")
    print("  * attack <username>   -> Attack user (tune scrypt, PBKDF2, bcrypt & Argon2id costs)")
    print("  * benchmark           -> Live 3-way benchmark + theoretical bcrypt & Argon2id table")
    print("  * compare <size>      -> Theoretical crack time for custom dictionary (e.g., compare 100M)")
    print("  * hash <salt> <word>  -> Compute & time both scrypt and PBKDF2 side by side")
    print("  * username:password   -> Submit a cracked password (e.g., alice:password123)")
    print("  * report              -> Submit your slowdown report & explanation to finish Level 4")
    print("  * info                -> Re-display the slow hashing & cost factor briefing")
    print("  * db                  -> Re-display the leaked database table")
    print("  * words               -> Re-display the candidate wordlist")
    print("  * help                -> Re-display these instructions")
    print("  * quit                -> Exit the game")
    print("=" * 105)

def print_answer_key(db_data, targets):
    """Displays the instructor answer key directly in the terminal for debugging."""
    print("\n" + "=" * 105)
    print("  [DEBUG] INSTRUCTOR ANSWER SHEET (LEVEL 4)")
    print("=" * 105)
    print(f"  {'USER':<8} | {'PLAINTEXT':<18} | {'SALT':<8} | {'IN WORDLIST?':<12} | {'COPY-PASTE INPUT'}")
    print("-" * 105)
    for u, info in db_data.items():
        submission = f"{u}:{targets[u]}"
        in_wl = "YES (Weak)" if info["weak"] else "NO (Strong)"
        print(f"  {u:<8} | {targets[u]:<18} | {info['salt']:<8} | {in_wl:<12} | {submission}")
    print("-" * 105)
    print("  Tip: Type 'solve' at the prompt to auto-complete the level.")
    print("=" * 105)

def print_theoretical_table(dict_size=10_000_000):
    """Displays theoretical CPU vs. GPU crack times including bcrypt and Argon2id."""
    size_lbl = format_size_label(dict_size)
    cpu_col = f"CPU ({size_lbl} WORD TIME)"
    gpu_col = f"GPU ({size_lbl} WORD TIME)"

    print("\n" + "=" * 112)
    print(f"  THEORETICAL CRACK TIME COMPARISON ({dict_size:,}-Word Dictionary | Standard OWASP Costs)")
    print("=" * 112)
    print(f"  {'ALGORITHM':<28} | {'1 CPU CORE':<13} | {cpu_col:<20} | {'RTX 4090 GPU':<14} | {gpu_col}")
    print("-" * 112)
    for name, cpu_rate, gpu_rate in THEORETICAL_REF:
        cpu_str = f"~{cpu_rate:,}/s"
        gpu_str = f"~{gpu_rate:,}/s" if gpu_rate < 1_000_000_000 else f"~{gpu_rate // 1_000_000_000}B/s"
        print(f"  {name:<28} | {cpu_str:<13} | {format_duration(dict_size / cpu_rate):<20} | {gpu_str:<14} | {format_duration(dict_size / gpu_rate)}")
    print("-" * 112)
    print("  Note: Memory-hard algorithms (scrypt, Argon2id) limit GPU parallelism, keeping")
    print("  offline GPU attacks slow even on high-end hardware.")
    print("=" * 112)

def measure_fast_rate(salt, word):
    """Measures salted SHA-256 guesses per second."""
    fast_iters = 10000
    t0 = time.perf_counter()
    for _ in range(fast_iters):
        fast_hash(salt, word)
    fast_elapsed = time.perf_counter() - t0
    return fast_iters / fast_elapsed if fast_elapsed > 0 else 1_000_000

def run_benchmark():
    """Measures SHA-256 vs. PBKDF2 vs. scrypt and shows theoretical bcrypt & Argon2id reference."""
    print("\n[*] Running live 3-way speed benchmark (SHA-256 vs. PBKDF2 vs. scrypt)...", flush=True)
    sample_salt = "a1b2c3d4"
    sample_pwd = "password123"
    dict_size = 10_000_000

    fast_rate = measure_fast_rate(sample_salt, sample_pwd)

    # Measure PBKDF2
    pbkdf2_runs = 3
    t0 = time.perf_counter()
    for _ in range(pbkdf2_runs):
        slow_hash("pbkdf2", sample_salt, sample_pwd)
    pbkdf2_elapsed = time.perf_counter() - t0
    pbkdf2_rate = pbkdf2_runs / pbkdf2_elapsed
    pbkdf2_ms = (pbkdf2_elapsed / pbkdf2_runs) * 1000
    pbkdf2_slowdown = fast_rate / pbkdf2_rate

    # Measure scrypt
    scrypt_runs = 5
    t0 = time.perf_counter()
    for _ in range(scrypt_runs):
        slow_hash("scrypt", sample_salt, sample_pwd)
    scrypt_elapsed = time.perf_counter() - t0
    scrypt_rate = scrypt_runs / scrypt_elapsed
    scrypt_ms = (scrypt_elapsed / scrypt_runs) * 1000
    scrypt_slowdown = fast_rate / scrypt_rate

    print("\n" + "=" * 104)
    print("  LIVE BENCHMARK RESULTS (Measured on Your CPU)")
    print("=" * 104)
    print(f"  {'ALGORITHM':<26} | {'GUESSES / SEC':<15} | {'1 LOGIN':<11} | {'SLOWDOWN':<12} | {'10M WORD TIME TAKEN'}")
    print("-" * 104)
    print(f"  {'Level 3: Salted SHA-256':<26} | {fast_rate:>13,.0f}/s | {'<0.01 ms':<11} | {'1x (base)':<12} | {format_duration(dict_size / fast_rate)}")
    print(f"  {f'Level 4: pbkdf2({PBKDF2_ITERS // 1000}k)':<26} | {pbkdf2_rate:>13,.2f}/s | {f'{pbkdf2_ms:.1f} ms':<11} | {f'~{pbkdf2_slowdown:,.0f}x':<12} | {format_duration(dict_size / pbkdf2_rate)}")
    print(f"  {f'Level 4: scrypt(N={SCRYPT_N})':<26} | {scrypt_rate:>13,.2f}/s | {f'{scrypt_ms:.1f} ms':<11} | {f'~{scrypt_slowdown:,.0f}x':<12} | {format_duration(dict_size / scrypt_rate)}")
    print("=" * 104)

    # Show theoretical reference for bcrypt and Argon2id alongside them
    print_theoretical_table(dict_size)

    return {
        "fast_rate": fast_rate,
        "pbkdf2_rate": pbkdf2_rate,
        "pbkdf2_slowdown": pbkdf2_slowdown,
        "pbkdf2_ms": pbkdf2_ms,
        "pbkdf2_dict_time": dict_size / pbkdf2_rate,
        "scrypt_rate": scrypt_rate,
        "scrypt_slowdown": scrypt_slowdown,
        "scrypt_ms": scrypt_ms,
        "scrypt_dict_time": dict_size / scrypt_rate,
    }

def run_level_4():
    print("=" * 60)
    print("  MODULE 1: CRACK THE LEAK - LEVEL 4")
    print("  Topic: Slow Password Hashing (scrypt vs. PBKDF2)")
    print("=" * 60)
    print("\nScenario: 'SlowHash Corp' upgraded from fast hashes to deliberately slow")
    print("password hashes. Below, each leaked account shows BOTH its scrypt and PBKDF2")
    print("hashes side by side so you can compare them directly.")
    print("Initializing leaked database (this takes a moment because the hashes are slow!)...", flush=True)

    user_profiles = [
        ("alice",   "password123",    "Weak password (in wordlist)", True),
        ("bob",     "letmein",        "Weak password (in wordlist)", True),
        ("charlie", "Tr0ub4dor&3",    "Strong password",             False),
        ("diana",   "sunshine",       "Weak password (in wordlist)", True),
        ("evan",    "c0rrect-h0rse!", "Strong password",             False),
        ("frank",   "9x!Kp2#vQ8m",    "Strong password",             False),
    ]

    candidate_wordlist = [
        "123456", "admin123", "welcome", "password123",
        "dragon", "football", "letmein", "monkey",
        "iloveyou", "sunshine", "secret", "qwerty"
    ]

    db_data = {}
    targets = {}

    for user, pwd, clue, is_weak in user_profiles:
        salt = "".join(random.choices("0123456789abcdef", k=8))
        s_hash = slow_hash("scrypt", salt, pwd)
        p_hash = slow_hash("pbkdf2", salt, pwd)
        db_data[user] = {
            "scrypt_hash": s_hash,
            "pbkdf2_hash": p_hash,
            "salt": salt,
            "clue": clue,
            "weak": is_weak,
        }
        targets[user] = pwd

    # Save instructor answer key
    try:
        with open("answer_key_level4.txt", "w", encoding="utf-8") as f:
            f.write("=== LEVEL 4 INSTRUCTOR ANSWER KEY ===\n\n")
            f.write(f"{'USER':<10} | {'PASSWORD':<18} | {'SALT':<10} | {'WEAK?':<8} | {'SUBMISSION'}\n")
            f.write("-" * 80 + "\n")
            for u, pwd in targets.items():
                sub = f"{u}:{pwd}"
                f.write(f"{u:<10} | {pwd:<18} | {db_data[u]['salt']:<10} | {str(db_data[u]['weak']):<8} | {sub}\n")
            f.write("\n=== QUICK COPY-PASTE SUBMISSIONS (WEAK ACCOUNTS) ===\n")
            for u, pwd in targets.items():
                if db_data[u]["weak"]:
                    f.write(f"{u}:{pwd}\n")
    except Exception as e:
        print(f"[!] Note: Could not save local answer key ({e})")

    recovered = {}
    benchmark_stats = None
    level_complete = False

    print_briefing()
    print_database(db_data, recovered)
    print_wordlist(candidate_wordlist)
    print_instructions()

    while not level_complete:
        status_tag = f"Cracked: {len(recovered)} | Benchmark: {'Done' if benchmark_stats else 'Pending'}"
        user_input = input(f"\n[Level 4] ({status_tag}) > ").strip()
        lower_input = user_input.lower()

        if lower_input == "quit":
            sys.exit(0)

        elif lower_input in ["info", "briefing"]:
            print_briefing()
            continue

        elif lower_input in ["db", "leak", "database"]:
            print_database(db_data, recovered)
            continue

        elif lower_input == "words":
            print_wordlist(candidate_wordlist)
            continue

        elif lower_input == "help":
            print_instructions()
            continue

        elif lower_input in ["answers", "key", "debug"]:
            print_answer_key(db_data, targets)
            continue

        elif lower_input == "solve":
            print("\n[*] [DEBUG] Auto-solving Level 4...")
            recovered["alice"] = targets["alice"]
            benchmark_stats = run_benchmark()
            print(f"[+] Compromised alice (alice:{targets['alice']})")
            level_complete = True
            continue

        elif lower_input == "benchmark":
            benchmark_stats = run_benchmark()
            continue

        elif lower_input == "compare" or lower_input.startswith("compare "):
            parts = user_input.split()
            if len(parts) == 1:
                print_theoretical_table(10_000_000)
            elif len(parts) == 2:
                try:
                    custom_size = parse_dict_size(parts[1])
                    if custom_size <= 0:
                        raise ValueError
                    print_theoretical_table(custom_size)
                except ValueError:
                    print("[X] Invalid size. Examples: compare 10M, compare 100M, compare 1B, compare 500000")
            else:
                print("[X] Invalid format. Use: compare <size> (e.g., compare 100M)")
            continue

        elif lower_input.startswith("attack "):
            parts = user_input.split()
            if len(parts) != 2:
                print("[X] Invalid format. Use: attack <username> (e.g., attack alice)")
                continue

            target_user = parts[1].lower()
            if target_user not in db_data:
                print("[X] Unknown username.")
                continue

            # Optional cost-factor customization for live and theoretical algorithms
            print("\n  [Optional: Customize Cost Factors for This Attack]")
            print("  Press Enter at any prompt to keep the default value.")
            scrypt_exp = prompt_int_in_range(
                f"  * [Live] scrypt N exponent (12 to 16 -> 2^12=4,096 to 2^16=65,536) [default {DEFAULT_SCRYPT_EXP}]: ",
                DEFAULT_SCRYPT_EXP, 12, 16
            )
            scrypt_n = 2**scrypt_exp
            scrypt_p = prompt_int_in_range(
                f"  * [Live] scrypt p parallelization (1 to 4) [default {SCRYPT_P}]: ",
                SCRYPT_P, 1, 4
            )
            pbkdf2_iters = prompt_int_in_range(
                f"  * [Live] PBKDF2 iterations (50,000 to 2,000,000) [default {PBKDF2_ITERS:,}]: ",
                PBKDF2_ITERS, 50_000, 2_000_000
            )
            bcrypt_rounds = prompt_int_in_range(
                f"  * [Theory] bcrypt rounds (8 to 15; each +1 doubles time) [default {DEFAULT_BCRYPT_ROUNDS}]: ",
                DEFAULT_BCRYPT_ROUNDS, 8, 15
            )
            argon2_mem = prompt_int_in_range(
                f"  * [Theory] Argon2id memory in MiB (16 to 256) [default {DEFAULT_ARGON2_MEM}]: ",
                DEFAULT_ARGON2_MEM, 16, 256
            )
            argon2_time = prompt_int_in_range(
                f"  * [Theory] Argon2id time/iterations (1 to 6) [default {DEFAULT_ARGON2_TIME}]: ",
                DEFAULT_ARGON2_TIME, 1, 6
            )

            scrypt_ram_mib = (128 * scrypt_n * SCRYPT_R) // (1024 * 1024)
            user_salt = db_data[target_user]["salt"]

            # Use stored hashes if defaults were kept; otherwise re-hash target for the custom experiment
            if scrypt_n == SCRYPT_N and scrypt_p == SCRYPT_P:
                scrypt_target = db_data[target_user]["scrypt_hash"]
            else:
                scrypt_target = slow_hash("scrypt", user_salt, targets[target_user], n=scrypt_n, p=scrypt_p)

            if pbkdf2_iters == PBKDF2_ITERS:
                pbkdf2_target = db_data[target_user]["pbkdf2_hash"]
            else:
                pbkdf2_target = slow_hash("pbkdf2", user_salt, targets[target_user], iterations=pbkdf2_iters)

            print(f"\n[*] Attacking '{target_user}' (salt={user_salt})...")
            print(f"    Live   : scrypt(N=2^{scrypt_exp}={scrypt_n}, p={scrypt_p}, ~{scrypt_ram_mib} MiB) | PBKDF2({pbkdf2_iters:,} iters)")
            print(f"    Theory : bcrypt(rounds={bcrypt_rounds}) | Argon2id({argon2_mem} MiB, t={argon2_time})", flush=True)

            # 1. Attack scrypt hash
            t0 = time.perf_counter()
            guesses = 0
            found_pwd = None
            for word in candidate_wordlist:
                guesses += 1
                if slow_hash("scrypt", user_salt, word, n=scrypt_n, p=scrypt_p) == scrypt_target:
                    found_pwd = word
                    break
            scrypt_elapsed = time.perf_counter() - t0
            scrypt_rate = guesses / scrypt_elapsed if scrypt_elapsed > 0 else 0

            # 2. Attack PBKDF2 hash
            t0 = time.perf_counter()
            for word in candidate_wordlist[:guesses]:
                if slow_hash("pbkdf2", user_salt, word, iterations=pbkdf2_iters) == pbkdf2_target:
                    break
            pbkdf2_elapsed = time.perf_counter() - t0
            pbkdf2_rate = guesses / pbkdf2_elapsed if pbkdf2_elapsed > 0 else 0

            # 3. Measure Level 3 salted SHA-256 speed
            fast_rate = measure_fast_rate(user_salt, candidate_wordlist[0])
            fast_equiv_time = guesses / fast_rate
            dict_size = 10_000_000

            # 4. Calculate theoretical bcrypt and Argon2id speeds
            bcrypt_rate = theoretical_bcrypt_rate(bcrypt_rounds)
            argon2_rate = theoretical_argon2_rate(argon2_mem, argon2_time)
            theoretical_rows = [
                (f"Theory: bcrypt (r={bcrypt_rounds})", bcrypt_rate),
                (f"Theory: Argon2id ({argon2_mem}M,t={argon2_time})", argon2_rate),
            ]

            if found_pwd:
                print(f"[+] MATCH FOUND for '{target_user}': '{found_pwd}' (after {guesses}/{len(candidate_wordlist)} words)")
                print(f"    Submit it with: {target_user}:{found_pwd}")
            else:
                print(f"[-] No match found for '{target_user}' in the {len(candidate_wordlist)}-word list.")
                print("    This account likely uses a strong password outside the small wordlist.")

            pbkdf2_label = f"PBKDF2 ({pbkdf2_iters // 1000}k iters)"
            scrypt_label = f"scrypt (N=2^{scrypt_exp}, p={scrypt_p})"
            small_list_col = f"{guesses}/{len(candidate_wordlist)} WORD TIME"

            print("\n" + "=" * 108)
            print(f"  SIDE-BY-SIDE ATTACK COMPARISON ({guesses} of {len(candidate_wordlist)} words tested against '{target_user}')")
            print("=" * 108)
            print(f"  {'ALGORITHM':<30} | {small_list_col:<17} | {'GUESSES / SEC':<15} | {'SLOWDOWN':<11} | {'10M WORD TIME TAKEN'}")
            print("-" * 108)
            print(f"  {'Level 3: Salted SHA-256':<30} | {format_duration(fast_equiv_time):<17} | {fast_rate:>13,.0f}/s | {'1x (base)':<11} | {format_duration(dict_size / fast_rate)}")
            print(f"  {pbkdf2_label:<30} | {format_duration(pbkdf2_elapsed):<17} | {pbkdf2_rate:>13,.2f}/s | {f'~{fast_rate / pbkdf2_rate:,.0f}x':<11} | {format_duration(dict_size / pbkdf2_rate)}")
            print(f"  {scrypt_label:<30} | {format_duration(scrypt_elapsed):<17} | {scrypt_rate:>13,.2f}/s | {f'~{fast_rate / scrypt_rate:,.0f}x':<11} | {format_duration(dict_size / scrypt_rate)}")
            print("-" * 108)
            for label, theo_rate in theoretical_rows:
                theo_time = guesses / theo_rate
                theo_slowdown = fast_rate / theo_rate
                print(f"  {label:<30} | {f'~{format_duration(theo_time)}':<17} | {f'~{theo_rate:,.2f}/s':>15} | {f'~{theo_slowdown:,.0f}x':<11} | ~{format_duration(dict_size / theo_rate)}")
            print("=" * 108)
            continue

        elif lower_input.startswith("hash "):
            parts = user_input.split()
            if len(parts) >= 3:
                salt_choice = parts[1]
                word_choice = " ".join(parts[2:])

                t0 = time.perf_counter()
                s_res = slow_hash("scrypt", salt_choice, word_choice)
                s_ms = (time.perf_counter() - t0) * 1000

                t0 = time.perf_counter()
                p_res = slow_hash("pbkdf2", salt_choice, word_choice)
                p_ms = (time.perf_counter() - t0) * 1000

                print(f"\n[*] Side-by-Side Hash of salt '{salt_choice}' + '{word_choice}':")
                print(f"    scrypt(N={SCRYPT_N}) [{s_ms:6.1f} ms] : {s_res}")
                print(f"    pbkdf2({PBKDF2_ITERS // 1000}k)    [{p_ms:6.1f} ms] : {p_res}")
            else:
                print("[X] Invalid format. Use: hash <salt> <word> (e.g., hash a1b2c3d4 password123)")
            continue

        elif ":" in user_input:
            parts = user_input.split(":", 1)
            target_user = parts[0].strip().lower()
            pass_input = parts[1].strip()

            if target_user not in targets:
                print("[X] Unknown username.")
                continue
            if target_user in recovered:
                print(f"[!] You already recovered {target_user}'s password!")
                continue

            user_salt = db_data[target_user]["salt"]
            if slow_hash("scrypt", user_salt, pass_input) == db_data[target_user]["scrypt_hash"]:
                print(f"[+] SUCCESS! Cracked {target_user}'s password: '{pass_input}'")
                recovered[target_user] = pass_input
                if len(recovered) >= 1 and benchmark_stats:
                    print("    You have met the cracking & benchmark requirements! Type 'report' to finish.")
                elif len(recovered) >= 1:
                    print("    Next step: run 'benchmark', then type 'report' to complete the level.")
            else:
                print(f"[X] Incorrect password for {target_user}. Hash mismatch.")
            continue

        elif lower_input == "report":
            if len(recovered) < 1:
                print("[X] You must recover at least 1 weak password before submitting your report.")
                continue
            if not benchmark_stats:
                print("[X] Please run 'benchmark' first so you have your measured slowdown numbers.")
                continue

            print("\n" + "=" * 95)
            print("  LEVEL 4 COMPLETION REPORT")
            print("=" * 95)
            print(f"  PBKDF2 Slowdown : ~{benchmark_stats['pbkdf2_slowdown']:,.0f}x slower ({benchmark_stats['pbkdf2_ms']:.1f} ms/login | 10M-word time: {format_duration(benchmark_stats['pbkdf2_dict_time'])})")
            print(f"  scrypt Slowdown : ~{benchmark_stats['scrypt_slowdown']:,.0f}x slower ({benchmark_stats['scrypt_ms']:.1f} ms/login | 10M-word time: {format_duration(benchmark_stats['scrypt_dict_time'])})\n")

            measured = input("  1. What slowdown factor did you measure (e.g., 50000x)? > ").strip()
            explanation = input("  2. Briefly explain why cost parameters hurt attackers more than legitimate users:\n     > ").strip()

            if not measured or len(explanation) < 15:
                print("[X] Please provide both your measured slowdown and a brief explanation (at least a sentence).")
                continue

            print("\n[+] Report recorded!")
            print(f"    Measured Slowdown : {measured}")
            print(f"    Explanation       : {explanation}")
            level_complete = True
            continue

        else:
            print("[X] Invalid command. Type 'help', 'info', 'db', 'words', 'benchmark', 'compare <size>', 'attack <user>', 'hash <salt> <word>', 'username:password', or 'report'.")

    print("\n" + "=" * 60)
    print("[+] LEVEL 4 COMPLETE! You experienced how slow password hashing")
    print("    dramatically raises attacker cost while keeping logins fast.")
    print("=" * 60 + "\n")

if __name__ == "__main__":
    clear_screen()
    run_level_4()