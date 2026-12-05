import ece576_level1
import ece576_level2
import ece576_level3
import ece576_level4

def main_menu():
    while True:
        print("\n" + "=" * 55)
        print("  ECE 576 - MODULE 1: CRACK THE LEAK")
        print("=" * 55)
        print("  1. Level 1")
        print("  2. Level 2 (Unsalted Hashes & DIY Rainbow Table)")
        print("  3. Level 3 (Salted Fast Hashes)")
        print("  4. Level 4 (Slow Password Hashing: scrypt & PBKDF2)")
        print("  q. Quit")
        print("=" * 55)

        choice = input("Select a level (1-4 or q): ").strip().lower()

        try:
            if choice == "1":
                ece576_level1.run_level_1()
            elif choice == "2":
                ece576_level2.run_level_2()
            elif choice == "3":
                ece576_level3.run_level_3()
            elif choice == "4":
                ece576_level4.run_level_4()
            elif choice in ["q", "quit"]:
                print("Goodbye!")
                break
            else:
                print("[X] Invalid choice. Please enter 1, 2, 3, 4, or q.")
        except SystemExit:
            print("\n[*] Returned to Main Menu.")

if __name__ == "__main__":
    main_menu()
