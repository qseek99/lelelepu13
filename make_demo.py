import os, shutil

def make(folder, screens):
    os.makedirs(folder, exist_ok=True)
    for i, name in enumerate(screens):
        shutil.copy(f"ref/{name}.png", f"{folder}/{i * 1000}.png")

make("demo_ok", ["vystavka05"] * 3 + ["navigation"] * 6)
make("demo_fail", ["vystavka05"] * 3 + ["ozhidanie"] * 3)