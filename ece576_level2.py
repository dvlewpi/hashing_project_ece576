import hashlib
import random
import sys

# Fix Windows terminal crashes caused by emojis and special characters
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ALGO_INFO = {
    "md5": ("MD5", "md5"),
    "sha1": ("SHA-1", "sha1"),
    "sha-1": ("SHA-1", "sha1"),
    "sha256": ("SHA-256", "sha256"),
    "sha-256": ("SHA-256", "sha256"),
    "sha2": ("SHA-256", "sha256"),
    "sha3": ("SHA3-256", "sha3_256"),
    "sha3_256": ("SHA3-256", "sha3_256"),
    "sha3-256": ("SHA3-256", "sha3_256"),
}

def compute_hash(algo_key, word):
    """Computes the hex digest for a given algorithm key and plaintext word."""
    if algo_key == "md5":
        return hashlib.md5(word.encode()).hexdigest()
    elif algo_key == "sha1":
        return hashlib.sha1(word.encode()).hexdigest()
    elif algo_key == "sha256":
        return hashlib.sha256(word.encode()).hexdigest()
    elif algo_key == "sha3_256":
        return hashlib.sha3_256(word.encode()).hexdigest()
    raise ValueError(f"Unsupported algorithm: {algo_key}")

def clear_screen():
    print("\n" + "=" * 60 + "\n")

def print_database(db_data, recovered):
    """Displays the leaked database records."""
    print("\n" + "=" * 85)
    print("  STOLEN DATABASE LEAK (FastHash Inc)")
    print("=" * 85)
    print(f"  {'USERNAME':<10} | {'STORED HASH VALUE':<64} | {'STATUS'}")
    print("-" * 85)
    for user, info in db_data.items():
        status = "[COMPROMISED]" if user in recovered else ""
        print(f"  {user:<10} | {info['hash']:<64} | {status}")
    print("-" * 85)

def print_wordlist(candidate_wordlist):
    """Displays the candidate password wordlist."""
    print("\n--- CANDIDATE PASSWORD WORDLIST ---")
    print(", ".join(candidate_wordlist))
    print("-" * 35)

def print_rainbow_table(player_table):
    """Displays the player-built rainbow lookup table grouped by algorithm."""
    print("\n" + "=" * 85)
    print("  YOUR RAINBOW LOOKUP TABLE (Player-Built)")
    print("=" * 85)

    total_entries = sum(len(entries) for entries in player_table.values())
    if total_entries == 0:
        print("  [Empty] You haven't added any hashes yet.")
        print("  Use 'hash <algo> <word>' or 'build <algo>' to populate your table.")
        print("=" * 85)
        return

    print(f"{'ALGO':<12} | {'HASH VALUE':<64} | {'PLAINTEXT'}")
    print("-" * 85)

    for display_name, entries in player_table.items():
        if not entries:
            continue
        for h_val, pwd in entries.items():
            print(f"{display_name:<12} | {h_val:<64} | {pwd}")
        print("-" * 85)

    print(f"  Total entries in table: {total_entries}")
    print("=" * 85)

def print_instructions():
    """Displays the game instructions and available commands."""
    print("\n" + "=" * 85)
    print("  HOW TO PLAY")
    print("=" * 85)
    print("  1. Inspect the STOLEN DATABASE LEAK above. Identify the hash algorithms")
    print("     by length: MD5 (32 chars), SHA-1 (40 chars), SHA-256 / SHA3-256 (64 chars).")
    print("  2. Build your own Rainbow Table from the candidate wordlist:")
    print("     * Single entry: Type 'hash <algo> <word>' (e.g., hash md5 password123)")
    print("       to hash a word and add it to your rainbow table.")
    print("     * Batch build:  Type 'build <algo>' (e.g., build md5) to hash the entire")
    print("       candidate wordlist for that algorithm and add it to your table.")
    print("  3. View your table with 'table' and match hashes against the leaked database.")
    print("  4. Watch for Equality Leaks! Because no salts were used, users with the")
    print("     same password and algorithm will have identical hashes.")
    print("  5. Submit cracked passwords by typing 'username:password' (e.g., alice:password123).")
    print("     Compromise all 10 user accounts to complete the level!")
    print("\n[Available Commands]")
    print("  * hash <algo> <word> -> Hash one word & save to your table (md5, sha1, sha256, sha3_256)")
    print("  * build <algo>       -> Hash all candidate words for <algo> & save to your table")
    print("  * table              -> View your current rainbow lookup table")
    print("  * username:password  -> Submit a crack attempt (e.g., alice:password123)")
    print("  * db                 -> Re-display the leaked database records")
    print("  * words              -> Re-display the candidate password wordlist")
    print("  * help               -> Re-display these instructions")
    print("  * quit               -> Exit the game")
    print("=" * 85)

def print_answer_key(users, targets, db_data):
    """Displays the instructor answer key directly in the terminal for debugging."""
    print("\n" + "=" * 95)
    print("  [DEBUG] INSTRUCTOR ANSWER SHEET")
    print("=" * 95)
    print(f"  {'USER':<8} | {'PLAINTEXT':<12} | {'ALGO':<9} | {'COPY-PASTE INPUT':<20} | {'HASH (FIRST 24 CHARS)'}")
    print("-" * 95)
    for u in users:
        submission = f"{u}:{targets[u]}"
        short_hash = db_data[u]['hash'][:24] + "..."
        print(f"  {u:<8} | {targets[u]:<12} | {db_data[u]['algo']:<9} | {submission:<20} | {short_hash}")
    print("-" * 95)
    print("  Tip: Type 'solve' at the prompt to auto-complete the level.")
    print("=" * 95)

def run_level_2():
    print("=" * 60)
    print("  MODULE 1: CRACK THE LEAK - LEVEL 2")
    print("  Topic: Unsalted Fast Hashes & DIY Rainbow Tables")
    print("=" * 60)
    print("\nScenario: 'FastHash Inc' leaked a database of 10 user accounts.")
    print("Different hashing algorithms were used (MD5, SHA-1, SHA-256, SHA3-256)")
    print("with no salts. Build your own rainbow table to crack the leak!")

    # 10 Passwords (with intentional duplicates for equality leaks)
    passwords = [
        "password123", "admin123", "letmein", "sunshine", "iloveyou",
        "secret", "password123", "dragon", "football", "letmein"
    ]

    users = ["alice", "bob", "charlie", "diana", "evan", "frank", "grace", "hank", "irene", "jack"]
    algorithms = ["md5", "sha1", "sha256", "sha3_256"]

    # Randomize password and algorithm assignments
    shuffled_passwords = passwords.copy()
    random.shuffle(shuffled_passwords)

    db_data = {}
    targets = {}

    for i, user in enumerate(users):
        pwd = shuffled_passwords[i]
        algo = random.choice(algorithms)
        h = compute_hash(algo, pwd)
        db_data[user] = {"hash": h, "algo": algo}
        targets[user] = pwd

    candidate_wordlist = [
        "password123", "admin123", "letmein", "sunshine", "iloveyou",
        "secret", "monkey", "dragon", "football", "baseball", "123456"
    ]

    # Player-built rainbow table (starts empty)
    player_table = {
        "MD5": {},
        "SHA-1": {},
        "SHA-256": {},
        "SHA3-256": {},
    }

    # Save detailed answer key with copy-paste strings to local file for the instructor
    try:
        with open("answer_key_level2.txt", "w", encoding="utf-8") as f:
            f.write("=== LEVEL 2 INSTRUCTOR ANSWER KEY ===\n\n")
            f.write(f"{'USER':<10} | {'PASSWORD':<14} | {'ALGO':<10} | {'SUBMISSION':<22} | {'HASH'}\n")
            f.write("-" * 125 + "\n")
            for u in users:
                sub = f"{u}:{targets[u]}"
                f.write(f"{u:<10} | {targets[u]:<14} | {db_data[u]['algo']:<10} | {sub:<22} | {db_data[u]['hash']}\n")
            f.write("\n=== QUICK COPY-PASTE SUBMISSIONS ===\n")
            for u in users:
                f.write(f"{u}:{targets[u]}\n")
    except Exception as e:
        print(f"[!] Note: Could not save local answer key ({e})")

    recovered = {}

    # Display the database, wordlist, and instructions (table starts empty)
    print_database(db_data, recovered)
    print_wordlist(candidate_wordlist)
    print_instructions()

    while len(recovered) < len(targets):
        user_input = input("\n[FastHash_DB] > ").strip()
        lower_input = user_input.lower()

        if lower_input == 'quit':
            sys.exit(0)

        elif lower_input in ['db', 'leak', 'database']:
            print_database(db_data, recovered)
            continue

        elif lower_input == 'words':
            print_wordlist(candidate_wordlist)
            continue

        elif lower_input == 'table':
            print_rainbow_table(player_table)
            continue

        elif lower_input == 'help':
            print_instructions()
            continue

        # Hidden debug command to view answers in-terminal
        elif lower_input in ['answers', 'key', 'debug']:
            print_answer_key(users, targets, db_data)
            continue

        # Hidden debug command to immediately finish the level
        elif lower_input == 'solve':
            print("\n[*] [DEBUG] Auto-solving all remaining accounts...")
            for u in users:
                if u not in recovered:
                    recovered[u] = targets[u]
                    print(f"[+] Compromised {u} ({u}:{targets[u]} - {db_data[u]['algo'].upper()})")
            continue

        # Batch-build a section of the rainbow table for a specific algorithm
        elif lower_input.startswith("build "):
            parts = user_input.split()
            if len(parts) == 2:
                algo_input = parts[1].lower()
                if algo_input not in ALGO_INFO:
                    print("[X] Unknown algorithm. Choose from: md5, sha1, sha256, sha3_256")
                    continue

                display_name, algo_key = ALGO_INFO[algo_input]
                added = 0
                for word in candidate_wordlist:
                    h_val = compute_hash(algo_key, word)
                    if h_val not in player_table[display_name]:
                        player_table[display_name][h_val] = word
                        added += 1

                print(f"[+] Added {added} new {display_name} entries to your rainbow table.")
                print("    Type 'table' to view your rainbow table.")
            else:
                print("[X] Invalid format. Use: build <algo> (e.g., build md5)")
            continue

        # Hash a single word and add it to the player's rainbow table
        elif lower_input.startswith("hash "):
            parts = user_input.split()
            if len(parts) >= 3:
                algo_input = parts[1].lower()
                word_choice = " ".join(parts[2:])

                if algo_input not in ALGO_INFO:
                    print("[X] Unknown algorithm. Choose from: md5, sha1, sha256, sha3_256")
                    continue

                display_name, algo_key = ALGO_INFO[algo_input]
                res = compute_hash(algo_key, word_choice)
                player_table[display_name][res] = word_choice

                print(f"[*] [{display_name}] Hash of '{word_choice}':\n    {res}")
                print(f"    (Saved to your {display_name} rainbow table)")
            else:
                print("[X] Invalid format. Use: hash <algo> <word> (e.g., hash md5 password123)")
            continue

        # Allow format: username:password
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

            # Test guess against the user's specific algorithm
            user_algo = db_data[target_user]["algo"]
            hashed_guess = compute_hash(user_algo, pass_input)

            if hashed_guess == db_data[target_user]["hash"]:
                print(f"[+] SUCCESS! Cracked {target_user}'s password: '{pass_input}' (Algorithm was {user_algo.upper()})")
                recovered[target_user] = pass_input
                print(f"    Progress: {len(recovered)}/{len(targets)} accounts recovered.")

                # Check for shared equality leaks
                matching_users = [
                    u for u, data in db_data.items()
                    if data["hash"] == db_data[target_user]["hash"] and u not in recovered
                ]
                if matching_users:
                    print(f"[!] Equality Leak Detected! User(s) {matching_users} share this exact same hash/password combination!")
            else:
                print(f"[X] Incorrect password for {target_user}. Hash mismatch.")
        else:
            print("[X] Invalid command. Type 'help', 'db', 'words', 'table', 'build <algo>', 'hash <algo> <word>', or 'username:password'.")

    print("\n" + "=" * 60)
    print("[+] LEVEL 2 COMPLETE! You built your own rainbow table and recovered all 10 passwords.")
    print("=" * 60 + "\n")

if __name__ == "__main__":
    clear_screen()
    run_level_2()
