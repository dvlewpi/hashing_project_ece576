import ece576_level1
import ece576_level2
import ece576_level3
import ece576_level4
import ece576_module2

def main_menu():
    while True:
        print("\n" + "=" * 55)
        print("  ECE 576 - CYBERSECURITY LAB LAUNCHER")
        print("=" * 55)
        print("  1. Module 1 - Level 1")
        print("  2. Module 1 - Level 2 (Unsalted Hashes & Rainbow Table)")
        print("  3. Module 1 - Level 3 (Salted Fast Hashes)")
        print("  4. Module 1 - Level 4 (Slow Hashing: scrypt & PBKDF2)")
        print("  5. Module 2")
        print("  q. Quit")
        print("=" * 55)

        choice = input("Select an option (1-5 or q): ").strip().lower()

        try:
            if choice == "1":
                ece576_level1.run_level_1()
            elif choice == "2":
                ece576_level2.run_level_2()
            elif choice == "3":
                ece576_level3.run_level_3()
            elif choice == "4":
                ece576_level4.run_level_4()
            elif choice == "5":
                ece576_module2.run_module_2()
            elif choice in ["q", "quit"]:
                print("Goodbye!")
                break
            else:
                print("[X] Invalid choice. Please enter 1-5 or q.")
        except SystemExit:
            print("\n[*] Returned to Main Menu.")

if __name__ == "__main__":
    main_menu()