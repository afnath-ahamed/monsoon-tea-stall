# Lantern Leaf Café

A cozy idle game about running a small café kiosk in Japan during autumn. Earn yen from sales, collect tips, and watch the kiosk change as you buy upgrades.

Built with Python and Pygame. In development.

## Run the prototype

Use Python 3.12.

```text
python -m pip install -r requirements.txt
python main.py
```

The current prototype shows the leaf-pattern background in a resizable window.
The image fills the window while keeping its proportions. On Windows, it also
redraws as you drag a window edge.

Edit `settings.toml` to change the window title, starting size, or background
image. The image path is relative to the settings file.
