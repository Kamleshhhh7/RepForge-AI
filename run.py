import os
import sys
import subprocess

def run_app():
    root_dir = os.path.dirname(os.path.abspath(__file__))
    if os.path.exists(os.path.join(root_dir, "Main App")):
        app_dir = os.path.join(root_dir, "Main App")
    else:
        app_dir = os.path.join(root_dir, "ai-gym-coach", "Main App")
    main_file = os.path.join(app_dir, "main.py")
    streamlit_config_dir = os.path.join(app_dir, ".streamlit")

    if not os.path.exists(main_file):
        print(f"Error: Could not locate main.py at {main_file}")
        sys.exit(1)

    # Point Streamlit config directory locally so it never has permission issues
    os.environ["STREAMLIT_CONFIG_DIR"] = streamlit_config_dir
    os.environ["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"

    cmd = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        main_file,
        "--browser.gatherUsageStats=false",
    ] + sys.argv[1:]

    print("==================================================")
    print("  ⚡ RepForge AI")
    print("  Forge Better Form. Build Stronger Results.")
    print("==================================================")
    print(f"Launching Streamlit application from:\n  {main_file}\n")
    print("Starting server... Press Ctrl+C to stop.\n")

    try:
        subprocess.run(cmd, cwd=app_dir)
    except KeyboardInterrupt:
        print("\nRepForge AI application stopped.")
    except Exception as e:
        print(f"\nExecution error: {e}")

if __name__ == "__main__":
    run_app()
