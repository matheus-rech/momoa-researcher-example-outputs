import re

def parse_and_print_profile(profile_file):
    """
    Parses the text output of cProfile and prints the top cumulative time consumers.
    """
    try:
        with open(profile_file, 'r') as f:
            content = f.readlines()

        stats_started = False
        profile_lines = []
        for line in content:
            if "ncalls  tottime  percall  cumtime  percall filename:lineno(function)" in line:
                stats_started = True
                continue
            if stats_started and line.strip() and not line.startswith('---'): # Stop at summary or empty lines
                profile_lines.append(line)
            elif stats_started and not line.strip(): # Stop at first empty line after stats
                break
            elif stats_started and line.startswith('---'): # Stop at benchmark summary
                break

        if not profile_lines:
            print("Could not find cProfile statistics in the file.")
            return

        print("\n--- Top Cumulative Time Consumers (Parsed from Text Profile) ---")
        print("ncalls  tottime  percall  cumtime  percall filename:lineno(function)")
        # Print only the top 20 lines for brevity, similar to pstats.print_stats(20)
        for line in profile_lines[:20]:
            print(line.strip())

    except FileNotFoundError:
        print(f"Error: Profile file '{profile_file}' not found.")
    except Exception as e:
        print(f"An error occurred during parsing: {e}")

if __name__ == "__main__":
    parse_and_print_profile('optimized_profile.txt')