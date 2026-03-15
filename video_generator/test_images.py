import urllib.request
import os

files = [
    "https://images.unsplash.com/photo-1456513080510-7bf3a84b82f8?q=80&w=1920&auto=format&fit=crop", # Study
    "https://images.unsplash.com/photo-1516321318423-f06f85e504b3?q=80&w=1920&auto=format&fit=crop", # Laptop
    "https://images.unsplash.com/photo-1434030216411-0b793f4b4173?q=80&w=1920&auto=format&fit=crop", # Writing
    "https://images.unsplash.com/photo-1501504905252-473c47e087f8?q=80&w=1920&auto=format&fit=crop"  # Coffee
]

os.makedirs("/tmp/video_assets_backgrounds", exist_ok=True)
for i, url in enumerate(files):
    urllib.request.urlretrieve(url, f"/tmp/video_assets_backgrounds/bg_{i}.jpg")
    print(f"Downloaded bg_{i}.jpg")
