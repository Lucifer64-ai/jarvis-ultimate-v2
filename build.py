#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
JARVIS Ultimate Build Script
Builds the executable using PyInstaller and creates Windows installer
"""

import os
import sys
import subprocess
import shutil
import argparse
from pathlib import Path


class Builder:
    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.build_dir = project_root / "build"
        self.dist_dir = project_root / "dist"
        self.installer_dir = project_root / "installer"
        self.spec_file = project_root / "build" / "jarvis.spec"
        self.assets_dir = project_root / "assets"
        self.version_info = project_root / "build" / "version_info.txt"

    def clean(self):
        """Clean build artifacts"""
        print("[INFO] Cleaning previous build artifacts...")
        for dir_path in [self.build_dir / "JARVIS", self.dist_dir / "JARVIS"]:
            if dir_path.exists():
                shutil.rmtree(dir_path)
                print(f"   Removed: {dir_path}")
        
        # Clean PyInstaller build cache
        pyi_build = self.build_dir / "build"
        if pyi_build.exists():
            shutil.rmtree(pyi_build)
            print(f"   Removed: {pyi_build}")
        
        # Clean installer output
        installer_output = self.installer_dir / "output"
        if installer_output.exists():
            shutil.rmtree(installer_output)
            print(f"   Removed: {installer_output}")

    def create_assets(self):
        """Проверить наличие статических иконок (генератор не используется)."""
        print("[INFO] Checking application icons...")
        required = [
            self.project_root / "assets" / "jarvis.ico",
            self.project_root / "assets" / "jarvis.png",
        ]
        missing = [str(path) for path in required if not path.is_file()]
        if missing:
            self._create_default_icon(self.project_root / "assets" / "jarvis.ico")
        for path in required:
            if path.is_file():
                size_kb = path.stat().st_size / 1024
                print(f"   [OK] Icon: {path.relative_to(self.project_root)} ({size_kb:.1f} KB)")
            else:
                print(f"   ⚠️ [WARN] Icon missing: {path.relative_to(self.project_root)}")

    def _create_default_icon(self, icon_path: Path):
        """Create a simple JARVIS icon using PIL"""
        try:
            from PIL import Image, ImageDraw
            
            # Create icon sizes
            sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
            images = []
            
            for size in sizes:
                img = Image.new('RGBA', size, (0, 0, 0, 0))
                draw = ImageDraw.Draw(img)
                
                # Draw arc reactor style circle
                margin = size[0] // 8
                center = size[0] // 2
                radius = center - margin
                
                # Outer ring
                draw.ellipse(
                    [margin, margin, size[0] - margin, size[1] - margin],
                    outline=(0, 200, 255, 255),
                    width=max(1, size[0] // 16)
                )
                
                # Middle ring
                draw.ellipse(
                    [margin * 2, margin * 2, size[0] - margin * 2, size[1] - margin * 2],
                    outline=(0, 255, 255, 200),
                    width=max(1, size[0] // 32)
                )
                
                # Inner circle
                inner_radius = radius // 2
                draw.ellipse(
                    [center - inner_radius, center - inner_radius,
                     center + inner_radius, center + inner_radius],
                    fill=(0, 255, 255, 200)
                )
                
                # Core
                core_radius = inner_radius // 2
                draw.ellipse(
                    [center - core_radius, center - core_radius,
                     center + core_radius, center + core_radius],
                    fill=(255, 255, 255, 255)
                )
                
                images.append(img)
            
            # Save as ICO
            images[0].save(
                icon_path,
                format='ICO',
                sizes=[img.size for img in images]
            )
            print(f"   [OK] Icon created: {icon_path}")
            
        except ImportError:
            print("   ⚠️ PIL not available, creating placeholder icon file")
            # Create empty file as placeholder
            icon_path.write_bytes(b'')
        except Exception as e:
            print(f"   ⚠️ Could not create icon: {e}")

    def _patch_pyinstaller_versioninfo(self):
        """Пatches PyInstaller's versioninfo.py to fix __repr__ TypeError.
        
        PyInstaller 6.x has a bug in utils/win32/versioninfo.py where StringFileInfo.__repr__
        uses '%'-formatting with a tuple kids, causing TypeError when >1 StringTable exists
        (e.g. EN + RU). This patch replaces '%' with .format() so the build can include
        Windows version metadata.
        """
        try:
            import PyInstaller.utils.win32.versioninfo as vi
            vi_path = Path(vi.__file__).parent / "versioninfo.py"
            if not vi_path.exists():
                return False
            
            content = vi_path.read_text(encoding='utf-8')
            
            # Fix StringFileInfo.__repr__: '...(%r)' % self.kids → '...({})'.format(self.kids)
            content = content.replace(
                "return 'versioninfo.StringFileInfo(%r)' % self.kids",
                "return 'versioninfo.StringFileInfo({})'.format(self.kids)"
            )
            
            # Fix VarFileInfo.__repr__ similarly if present
            content = content.replace(
                "return 'versioninfo.VarFileInfo(%r)' % self.kids",
                "return 'versioninfo.VarFileInfo({})'.format(self.kids)"
            )
            
            # Fix VSVersionInfo.__repr__ similarly if present
            content = content.replace(
                'return "versioninfo.VSVersionInfo(ffi=%r, kids=%r)" % (self.ffi, self.kids)',
                'return "versioninfo.VSVersionInfo(ffi={}, kids={})".format(self.ffi, self.kids)'
            )
            
            vi_path.write_text(content, encoding='utf-8')
            print(f"[OK] Patched PyInstaller versioninfo.py: {vi_path}")
            return True
        except Exception as e:
            print(f"[WARNING] Could not patch PyInstaller versioninfo.py: {e}")
            return False

    def build_executable(self, clean: bool = True, debug: bool = False, fix_version_info: bool = False):
        """Build executable using PyInstaller"""
        if clean:
            self.clean()
        
        self.create_assets()
        
        print("[INFO] Building executable with PyInstaller...")
        
        # Optional: patch PyInstaller versioninfo.py to support Windows version metadata
        if fix_version_info:
            self._patch_pyinstaller_versioninfo()
        
        # Check if spec file exists
        if not self.spec_file.exists():
            print(f"[ERROR] Spec file not found: {self.spec_file}")
            return False
        
        # Read and potentially modify spec for debug mode
        spec_content = self.spec_file.read_text(encoding='utf-8')
        if debug:
            spec_content = spec_content.replace('console=False', 'console=True')
            spec_content = spec_content.replace('debug=False', 'debug=True')
        
        # Re-add version metadata if fix_version_info was applied
        if fix_version_info:
            spec_content = spec_content.replace(
                "    entitlements_file=None,\n)",
                "    entitlements_file=None,\n    version='version_info.txt',\n)"
            )
        
        # Write modified spec to build directory
        self.build_dir.mkdir(exist_ok=True)
        temp_spec = self.build_dir / "jarvis_build.spec"
        temp_spec.write_text(spec_content, encoding='utf-8')
        
        # Run PyInstaller
        cmd = [
            sys.executable, "-m", "PyInstaller",
            "--clean",
            "--noconfirm",
            str(temp_spec)
        ]
        
        print(f"   Running: {' '.join(cmd)}")
        result = subprocess.run(cmd, cwd=self.project_root)
        
        if result.returncode != 0:
            print("[ERROR] PyInstaller build failed!")
            return False
        
        # Check if executable was created
        exe_path = self.dist_dir / "JARVIS" / "JARVIS.exe"
        if exe_path.exists():
            print(f"[OK] Executable created: {exe_path}")
            return True
        else:
            print("[ERROR] Executable not found after build!")
            return False

    def prepare_installer_files(self, create_internal_zip: bool = False):
        """Prepare files for Inno Setup installer.

        Полный self-contained пакет: launcher + _internal + конфиги. Установщик
        ставит всё офлайн, без скачивания при установке.
        """
        print("[INFO] Preparing installer package...")

        # Create package directory structure
        package_dir = self.installer_dir / "package"
        if package_dir.exists():
            shutil.rmtree(package_dir)
        package_dir.mkdir(parents=True)

        dist_jarvis = self.dist_dir / "JARVIS"
        if not dist_jarvis.exists():
            print(f"[ERROR] Distribution directory not found: {dist_jarvis}")
            print("   Сначала соберите exe: python build.py --only-exe")
            return False

        for item in dist_jarvis.iterdir():
            if item.is_file():
                shutil.copy2(item, package_dir / item.name)
                print(f"   Copied: {item.name}")
            else:
                shutil.copytree(item, package_dir / item.name, dirs_exist_ok=True)
                print(f"   Copied dir: {item.name}")
        print(f"   [OK] Copied application files from {dist_jarvis}")

        # Copy root-level config files (config.json, .env.example, README.md)
        for root_file in ["config.json", ".env.example", "README.md"]:
            src = self.project_root / root_file
            dst = package_dir / root_file
            if src.exists():
                shutil.copy2(src, dst)
                print(f"   Copied: {root_file}")
            else:
                print(f"   ⚠️ Not found: {root_file}")

        # Ensure required directories exist
        for dir_name in ["data", "logs", "plugins", "models", "backups"]:
            (package_dir / dir_name).mkdir(exist_ok=True)
            print(f"   Created dir: {dir_name}")

        # Optionally create JARVIS_internal.zip for GitHub Releases
        if create_internal_zip:
            self.create_internal_zip(package_dir)

        print(f"[OK] Installer package ready: {package_dir}")
        return True
    
    def create_internal_zip(self, package_dir: Path):
        """Create JARVIS_internal.zip from dist/JARVIS/_internal for GitHub Releases"""
        import zipfile
        
        internal_src = self.dist_dir / "JARVIS" / "_internal"
        zip_path = package_dir / "JARVIS_internal.zip"
        
        if not internal_src.exists():
            print(f"   ⚠️ _internal directory not found: {internal_src}")
            return False
        
        print(f"   Creating {zip_path.name}...")
        try:
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
                for root, dirs, files in os.walk(internal_src):
                    for file in files:
                        file_path = Path(root) / file
                        arcname = file_path.relative_to(internal_src)
                        zf.write(file_path, arcname)
            
            size_mb = zip_path.stat().st_size / (1024 * 1024)
            print(f"   [OK] Created JARVIS_internal.zip ({size_mb:.1f} MB)")
            
            # Also copy to installer output for easy access
            output_dir = self.installer_dir / "output"
            output_dir.mkdir(exist_ok=True)
            shutil.copy2(zip_path, output_dir / "JARVIS_internal.zip")
            print(f"   [OK] Copied to installer/output/")
            return True
        except Exception as e:
            print(f"   [ERROR] Failed to create zip: {e}")
            return False

    def build_installer(self):
        """Build Windows installer using Inno Setup"""
        print("[INFO] Building Windows installer...")
        
        iss_file = self.installer_dir / "jarvis_installer.iss"
        if not iss_file.exists():
            print(f"[ERROR] Inno Setup script not found: {iss_file}")
            return False
        
        # Verify required package files exist before running ISCC
        package_dir = self.installer_dir / "package"
        required_files = ["JARVIS.exe", "config.json", ".env.example", "README.md"]
        missing = [f for f in required_files if not (package_dir / f).exists()]
        if missing:
            print(f"[ERROR] Missing required files in {package_dir}: {missing}")
            print("   Run prepare_installer_files() first or build the executable.")
            return False
        
        # Find ISCC (Inno Setup Compiler)
        iscc_paths = [
            "iscc",  # In PATH
            r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
            r"C:\Program Files\Inno Setup 6\ISCC.exe",
            r"C:\Program Files (x86)\Inno Setup 5\ISCC.exe",
            r"C:\Program Files\Inno Setup 5\ISCC.exe",
        ]
        
        iscc = None
        for path in iscc_paths:
            if path == "iscc":
                result = subprocess.run(["where", "iscc"], capture_output=True)
                if result.returncode == 0:
                    iscc = "iscc"
                    break
            else:
                if Path(path).exists():
                    iscc = path
                    break
        
        if not iscc:
            print("[ERROR] Inno Setup Compiler (ISCC) not found!")
            print("   Please install Inno Setup from https://jrsoftware.org/isdl.php")
            return False
        
        print(f"   Using ISCC: {iscc}")
        
        # Create output directory
        output_dir = self.installer_dir / "output"
        output_dir.mkdir(exist_ok=True)
        
        # Run ISCC
        cmd = [iscc, str(iss_file)]
        print(f"   Running: {' '.join(cmd)}")
        result = subprocess.run(cmd, cwd=self.installer_dir)
        
        if result.returncode != 0:
            print("[ERROR] Inno Setup build failed!")
            return False
        
        # Find created installer
        installers = list(output_dir.glob("*.exe"))
        if installers:
            print(f"[OK] Installer created: {installers[0]}")
            return True
        else:
            print("[ERROR] Installer not found in output directory!")
            return False

    def build_all(self, clean: bool = True, debug: bool = False, skip_installer: bool = False, create_internal_zip: bool = False, fix_version_info: bool = False):
        """Run complete build process"""
        print("=" * 50)
        print("  JARVIS Ultimate Build System")
        print("=" * 50)
        print()
        
        # Step 1: Build executable
        if not self.build_executable(clean=clean, debug=debug, fix_version_info=fix_version_info):
            return False
        
        # Step 2: Prepare installer files
        if not self.prepare_installer_files(create_internal_zip=create_internal_zip):
            return False
        
        # Step 3: Build installer (optional)
        if not skip_installer:
            if not self.build_installer():
                return False
        
        print()
        print("=" * 50)
        print("  [OK] BUILD COMPLETE!")
        print("=" * 50)
        print(f"  Executable: {self.dist_dir / 'JARVIS' / 'JARVIS.exe'}")
        if not skip_installer:
            installers = list((self.installer_dir / "output").glob("*.exe"))
            if installers:
                print(f"  Installer:  {installers[0]}")
        if create_internal_zip:
            zip_path = self.installer_dir / "output" / "JARVIS_internal.zip"
            if zip_path.exists():
                size_mb = zip_path.stat().st_size / (1024 * 1024)
                print(f"  Internal zip: {zip_path} ({size_mb:.1f} MB)")
        return True


def main():
    parser = argparse.ArgumentParser(description="JARVIS Ultimate Build Script")
    parser.add_argument("--clean", action="store_true", default=True, help="Clean before build")
    parser.add_argument("--no-clean", action="store_false", dest="clean", help="Don't clean before build")
    parser.add_argument("--debug", action="store_true", help="Build debug version")
    parser.add_argument("--skip-installer", action="store_true", help="Skip Inno Setup installer creation")
    parser.add_argument("--only-exe", action="store_true", help="Only build executable")
    parser.add_argument("--only-installer", action="store_true", help="Only build installer (requires existing exe)")
    parser.add_argument("--create-internal-zip", action="store_true", help="Create JARVIS_internal.zip for GitHub Releases")
    parser.add_argument("--fix-version-info", action="store_true", help="Patch PyInstaller versioninfo.py to support Windows version metadata (fixes TypeError with multiple StringTables)")
    
    args = parser.parse_args()

    project_root = Path(__file__).parent.absolute()
    builder = Builder(project_root)

    if args.only_installer:
        ok = builder.prepare_installer_files(create_internal_zip=args.create_internal_zip)
        if not ok:
            sys.exit(1)
        # Do NOT run build_installer() here - CI workflow runs ISCC directly
        print("[INFO] Installer package prepared. Run ISCC separately to build installer.")
    elif args.only_exe:
        ok = builder.build_executable(clean=args.clean, debug=args.debug, fix_version_info=args.fix_version_info)
        if not ok:
            sys.exit(1)
    else:
        ok = builder.build_all(clean=args.clean, debug=args.debug, skip_installer=args.skip_installer, create_internal_zip=args.create_internal_zip, fix_version_info=args.fix_version_info)
        if not ok:
            sys.exit(1)


if __name__ == "__main__":
    main()