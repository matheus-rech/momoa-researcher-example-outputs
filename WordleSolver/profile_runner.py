import subprocess
import sys
import os

# Ensure the output directory exists if necessary (though RUN stages to a flat temp dir)
# output_dir = "." 
# os.makedirs(output_dir, exist_ok=True)

profile_output_file = "optimized_profile.txt"
command = [
    sys.executable, # Use the current Python executable
    "-m",
    "cProfile",
    "-s",
    "cumtime",
    "benchmark.py"
]

print(f"Executing profiling command: {' '.join(command)}")

try:
    # Run cProfile and redirect stdout to the specified file
    with open(profile_output_file, "w") as f:
        result = subprocess.run(command, stdout=f, stderr=subprocess.PIPE, text=True, check=True)
    print(f"Profiling completed. Output saved to {profile_output_file}")
    if result.stderr:
        print("Stderr from cProfile:")
        print(result.stderr)
except subprocess.CalledProcessError as e:
    print(f"Error during profiling: {e}")
    print(f"Stdout: {e.stdout}")
    print(f"Stderr: {e.stderr}")
except FileNotFoundError:
    print(f"Error: Python executable or benchmark.py not found. Command: {' '.join(command)}")
except Exception as e:
    print(f"An unexpected error occurred: {e}")
