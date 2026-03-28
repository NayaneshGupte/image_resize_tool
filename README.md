# Image Optimisation Tool

A recursive image processing tool built with Python and Pillow. It optimizes images from a `resource/` folder into WebP format while preserving the directory structure.

## Features

- **Recursive Processing**: Automatically scans all subdirectories in the `resource/` folder.
- **WebP Conversion**:
  - PNG, BMP, GIF, TIFF are converted to **WebP lossless**.
  - JPEG/JPG are converted to **WebP lossy** (default quality: 90).
  - Existing WebP files are re-optimized.
- **Resizing**: Optional down-scaling based on maximum width or height.
- **Output Preservation**: Maintains the exact directory structure in the `output/` folder.

## Installation

This tool requires Python 3 and the **Pillow** library.

```bash
pip install Pillow
```

## Usage

Place your images in a folder named `resource` (in the same directory as `app.py`) and run:

```bash
python app.py
```

### Advanced Options

```bash
# Set custom quality for JPEG conversion
python app.py --quality 85

# Resize images if they exceed specified dimensions
python app.py --max-width 1600 --max-height 1200

# Specify custom input/output folders
python app.py --resource input_images --output optimized_images

# Preview without writing files
python app.py --dry-run
```

## License

MIT
