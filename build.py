# build.py
import PyInstaller.__main__
import os
import sys
import shutil

def clean_build():
    """Clean previous build artifacts"""
    folders = ['build', 'dist']
    for folder in folders:
        if os.path.exists(folder):
            shutil.rmtree(folder)
            print(f"Cleaned {folder}")
    
    spec_file = 'subtitle_downloader.spec'
    if os.path.exists(spec_file):
        os.remove(spec_file)
        print(f"Cleaned {spec_file}")

def build_app():
    """Build the application with PyInstaller"""
    
    # Get the main script path
    main_script = 'main.py' 
    
    # Icon path
    icon_path = 'app_icon.ico'
    
    # Ensure icon exists
    if not os.path.exists(icon_path):
        print(f"Icon file '{icon_path}' not found!")
        sys.exit(1)
    
    # Build command
    args = [
        main_script,
        '--name=SubtitleDownloader',
        '--onefile',  # Single executable
        '--windowed',  # No console window
        f'--icon={icon_path}',  # Set icon
        '--add-data=app_icon.ico;.',  # Include icon in the exe (Windows)
        # For Linux/macOS, use ':' instead of ';'
        # '--add-data=app_icon.ico:.',
        '--clean',
        '--noconfirm',
    ]
    
    # Add hidden imports (if needed)
    # args.append('--hidden-import=customtkinter')
    # args.append('--hidden-import=requests')
    
    # For debugging, add console for now
    # Remove --windowed and add --console for debugging
    
    print("Building application...")
    print(f"Command: pyinstaller {' '.join(args)}")
    print("=" * 60)
    
    PyInstaller.__main__.run(args)
    
    print("=" * 60)
    print("Build complete!")
    print("Executable location: dist/SubtitleDownloader.exe")
    
    # Optional: Copy additional files
    # shutil.copy('config.json', 'dist/')  # If you want to include default config

if __name__ == "__main__":
    # Ask user if they want to clean first
    response = input("Clean previous builds? (y/n): ").lower()
    if response == 'y':
        clean_build()
    
    build_app()