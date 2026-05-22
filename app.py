import os
import io
import sys
import base64
import json
import secrets
import string
import zipfile
from datetime import datetime
from pathlib import Path

from flask import Flask, render_template, request, jsonify, send_file, url_for
from flask_cors import CORS
from PIL import Image, ImageFilter, ImageEnhance
from io import BytesIO
import qrcode as qrcode_lib

app = Flask(__name__)
CORS(app)
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB max
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads')

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# ============================================================
# TOOLS CONFIG — all tools grouped by category
# ============================================================
TOOLS = {
    "design": {
        "name": "Design Tools",
        "icon": "paint-brush",
        "color": "pink",
        "tools": [
            {"id": "bg-remover", "name": "Background Remover", "desc": "Remove image backgrounds instantly with AI. Trim whitespace after removal.", "endpoint": "design_bg_remover"},
            {"id": "trim-image", "name": "Trim Image", "desc": "Auto-crop transparent whitespace around an image. Perfect after background removal.", "endpoint": "design_trim_image"},
            {"id": "image-cropper", "name": "Image Cropper", "desc": "Crop images to exact dimensions or aspect ratios.", "endpoint": "design_image_cropper"},
            {"id": "image-compressor", "name": "Image Compressor", "desc": "Compress images without losing quality. Adjust quality vs size.", "endpoint": "design_image_compressor"},
            {"id": "color-palette", "name": "Color Palette Generator", "desc": "Extract dominant colors from any image.", "endpoint": "design_color_palette"},
        ]
    },
    "media": {
        "name": "Media Tools",
        "icon": "film",
        "color": "blue",
        "tools": [
            {"id": "social-downloader", "name": "Social Media Downloader", "desc": "Download videos, audio & images from YouTube, Instagram, TikTok, Twitter/X, Facebook and more.", "endpoint": "media_social_downloader"},
            {"id": "pdf-converter", "name": "PDF Converter", "desc": "Convert images to PDF or PDF pages to images.", "endpoint": "media_pdf_converter"},
            {"id": "image-converter", "name": "Image Converter", "desc": "Convert between PNG, JPEG, WEBP, BMP, GIF, ICO formats.", "endpoint": "media_image_converter"},
            {"id": "video-to-audio", "name": "Video to Audio", "desc": "Extract audio from video files. Supports MP3, WAV, AAC output.", "endpoint": "media_video_to_audio"},
            {"id": "pdf-editor", "name": "PDF Editor", "desc": "Merge, split, compress, rotate, extract pages, watermark, password protect & unlock PDFs.", "endpoint": "media_pdf_editor"},
        ]
    },
    "text": {
        "name": "Text Tools",
        "icon": "font",
        "color": "green",
        "tools": [
            {"id": "word-counter", "name": "Word Counter", "desc": "Count words, characters, sentences, paragraphs, and reading time.", "endpoint": "text_word_counter"},
            {"id": "case-converter", "name": "Case Converter", "desc": "Convert text between uppercase, lowercase, title case, snake_case, camelCase.", "endpoint": "text_case_converter"},
            {"id": "text-diff", "name": "Text Diff Checker", "desc": "Compare two texts and see the differences side by side.", "endpoint": "text_diff"},
            {"id": "lorem-generator", "name": "Lorem Ipsum Generator", "desc": "Generate placeholder text for your designs and mockups.", "endpoint": "text_lorem_generator"},
            {"id": "markdown-editor", "name": "Markdown Editor", "desc": "Write markdown with live preview and Medium-like toolbar. Export to PDF or DOCX.", "endpoint": "text_markdown_editor"},
        ]
    },
    "dev": {
        "name": "Developer Tools",
        "icon": "code",
        "color": "purple",
        "tools": [
            {"id": "json-formatter", "name": "JSON Formatter", "desc": "Format, validate, and prettify JSON data.", "endpoint": "dev_json_formatter"},
            {"id": "url-encoder", "name": "URL Encoder / Decoder", "desc": "Encode or decode URLs and query strings.", "endpoint": "dev_url_encoder"},
            {"id": "base64", "name": "Base64 Encoder / Decoder", "desc": "Encode text to Base64 or decode Base64 back to text.", "endpoint": "dev_base64"},
            {"id": "hash-generator", "name": "Hash Generator", "desc": "Generate MD5, SHA1, SHA256, SHA512 hashes from text.", "endpoint": "dev_hash_generator"},
        ]
    },
    "utility": {
        "name": "Utility Tools",
        "icon": "wrench",
        "color": "amber",
        "tools": [
            {"id": "qr-generator", "name": "QR Code Generator", "desc": "Generate QR codes from URLs or text. Download as PNG.", "endpoint": "utility_qr_generator"},
            {"id": "password-generator", "name": "Password Generator", "desc": "Generate strong, secure passwords with custom rules.", "endpoint": "utility_password_generator"},
            {"id": "unit-converter", "name": "Unit Converter", "desc": "Convert between length, weight, temperature, volume, and speed units.", "endpoint": "utility_unit_converter"},
            {"id": "age-calculator", "name": "Age Calculator", "desc": "Calculate exact age between two dates in years, months, and days.", "endpoint": "utility_age_calculator"},
        ]
    },
}

ALL_TOOLS_FLAT = []
for cat_id, cat in TOOLS.items():
    for tool in cat["tools"]:
        ALL_TOOLS_FLAT.append({**tool, "category": cat_id, "category_name": cat["name"], "color": cat["color"]})


# ============================================================
# PAGES
# ============================================================
@app.route('/favicon.ico')
def favicon():
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#d946ef"/><stop offset="100%" stop-color="#7c3aed"/></linearGradient></defs><rect width="32" height="32" rx="8" fill="url(#g)"/><text x="16" y="22" text-anchor="middle" font-size="18" font-weight="bold" fill="white" font-family="sans-serif">⚡</text></svg>'
    return svg, 200, {'Content-Type': 'image/svg+xml'}

@app.route('/')
def index():
    return render_template('index.html', tools=TOOLS, all_tools=ALL_TOOLS_FLAT)

@app.route('/tool/<tool_id>')
def tool_page(tool_id):
    tool = next((t for t in ALL_TOOLS_FLAT if t['id'] == tool_id), None)
    if not tool:
        return "Tool not found", 404
    template_path = f"{tool['category']}/{tool['id'].replace('-', '_')}.html"
    return render_template(template_path, tool=tool, tools=TOOLS, all_tools=ALL_TOOLS_FLAT)


# ============================================================
# DESIGN TOOLS
# ============================================================
@app.route('/api/design/bg-remover', methods=['POST'])
def api_bg_remover():
    try:
        from rembg import remove, new_session
        file = request.files.get('image')
        if not file:
            return jsonify({"error": "No image uploaded"}), 400
        trim = request.form.get('trim', 'false') == 'true'

        img = Image.open(file.stream).convert('RGBA')
        session = new_session('isnet-general-use')
        result = remove(img, session=session)

        import numpy as np
        rgba = np.array(result)
        alpha = rgba[:, :, 3]

        # Nuke all background traces: alpha < 50 becomes fully transparent
        alpha[alpha < 50] = 0
        rgba[:, :, 3] = alpha

        if trim:
            ys, xs = np.where(alpha > 50)
            if len(ys) > 0:
                rgba = rgba[ys.min():ys.max() + 1, xs.min():xs.max() + 1]

        result = Image.fromarray(rgba, 'RGBA')

        buf = BytesIO()
        result.save(buf, format='PNG')
        buf.seek(0)
        b64 = base64.b64encode(buf.read()).decode()
        return jsonify({"image": f"data:image/png;base64,{b64}"})
    except ImportError:
        return jsonify({"error": "rembg not installed. Run: pip install rembg"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/design/trim-image', methods=['POST'])
def api_trim_image():
    try:
        file = request.files.get('image')
        if not file:
            return jsonify({"error": "No image uploaded"}), 400

        img = Image.open(file.stream).convert('RGBA')
        import numpy as np
        alpha = np.array(img.getchannel('A'))
        ys, xs = np.where(alpha > 50)
        if len(ys) == 0:
            return jsonify({"error": "No visible content found in image"}), 400

        img = img.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
        buf = BytesIO()
        img.save(buf, format='PNG')
        buf.seek(0)
        b64 = base64.b64encode(buf.read()).decode()
        return jsonify({
            "image": f"data:image/png;base64,{b64}",
            "original": f"{alpha.shape[1]}x{alpha.shape[0]}",
            "trimmed": f"{img.width}x{img.height}"
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/design/image-cropper', methods=['POST'])
def api_image_cropper():
    try:
        file = request.files.get('image')
        if not file:
            return jsonify({"error": "No image uploaded"}), 400
        img = Image.open(file.stream).convert('RGBA')
        x = int(request.form.get('x', 0))
        y = int(request.form.get('y', 0))
        w = int(request.form.get('w', img.width))
        h = int(request.form.get('h', img.height))
        cropped = img.crop((x, y, x + w, y + h))
        buf = BytesIO()
        cropped.save(buf, format='PNG')
        buf.seek(0)
        b64 = base64.b64encode(buf.read()).decode()
        return jsonify({
            "image": f"data:image/png;base64,{b64}",
            "width": cropped.width,
            "height": cropped.height
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/design/image-compressor', methods=['POST'])
def api_image_compressor():
    try:
        file = request.files.get('image')
        if not file:
            return jsonify({"error": "No image uploaded"}), 400
        quality = int(request.form.get('quality', 70))
        fmt = request.form.get('format', 'jpeg').lower()
        img = Image.open(file.stream).convert('RGB')
        buf = BytesIO()
        img.save(buf, format='JPEG' if fmt == 'jpeg' else 'PNG', quality=quality, optimize=True)
        buf.seek(0)
        b64 = base64.b64encode(buf.read()).decode()
        orig_size = len(file.read())
        new_size = buf.tell()
        mime = 'image/jpeg' if fmt == 'jpeg' else 'image/png'
        return jsonify({
            "image": f"data:{mime};base64,{b64}",
            "original_size": orig_size,
            "compressed_size": new_size,
            "savings_percent": round((1 - new_size / orig_size) * 100, 1) if orig_size > 0 else 0
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/design/color-palette', methods=['POST'])
def api_color_palette():
    try:
        file = request.files.get('image')
        if not file:
            return jsonify({"error": "No image uploaded"}), 400
        count = int(request.form.get('count', 6))
        img = Image.open(file.stream).convert('RGB')
        img = img.resize((150, 150))
        pixels = list(img.getdata())
        # Simple color quantization
        color_map = {}
        for p in pixels:
            quantized = (p[0] // 32 * 32, p[1] // 32 * 32, p[2] // 32 * 32)
            color_map[quantized] = color_map.get(quantized, 0) + 1
        sorted_colors = sorted(color_map.items(), key=lambda x: x[1], reverse=True)[:count]
        palette = [{"rgb": f"rgb({c[0]},{c[1]},{c[2]})", "hex": f"#{c[0]:02x}{c[1]:02x}{c[2]:02x}", "count": n} for c, n in sorted_colors]
        return jsonify({"palette": palette})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ============================================================
# MEDIA TOOLS
# ============================================================
@app.route('/api/media/social-info', methods=['POST'])
def api_social_info():
    try:
        url = request.form.get('url', '')
        if not url:
            return jsonify({"error": "No URL provided"}), 400
        import subprocess
        result = subprocess.run(
            [sys.executable, '-m', 'yt_dlp', '--dump-json', '--no-check-formats', '--no-warnings', url],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode != 0:
            err = result.stderr.strip() or 'Failed to fetch info'
            return jsonify({"error": err}), 400
        import json as _json
        item = _json.loads(result.stdout)

        formats = []
        seen = set()
        for f in item.get('formats', []):
            ext = f.get('ext', '')
            resolution = f.get('resolution') or f.get('format_note') or ''
            if ext and resolution and ext not in seen and f.get('format_id'):
                seen.add(ext)
                size = f.get('filesize') or f.get('filesize_approx') or 0
                formats.append({
                    "format_id": f['format_id'],
                    "resolution": str(resolution),
                    "filesize": size,
                    "ext": ext
                })

        thumbnails = item.get('thumbnails', [])
        best_thumb = thumbnails[-1]['url'] if thumbnails else item.get('thumbnail', '')

        return jsonify({
            "title": item.get('title', 'Unknown'),
            "duration": item.get('duration', 0),
            "thumbnail": best_thumb,
            "uploader": item.get('uploader') or item.get('channel', ''),
            "platform": item.get('extractor_key', '').replace('IE', ''),
            "description": (item.get('description', '') or '')[:200],
            "formats": formats[-10:],
            "is_playlist": False,
            "playlist_count": 0
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/media/social-download', methods=['POST'])
def api_social_download():
    try:
        url = request.form.get('url', '')
        media_type = request.form.get('type', 'video')
        out_dir = app.config['UPLOAD_FOLDER']
        token = secrets.token_hex(6)
        out_template = os.path.join(out_dir, f'{token}_%(title)s.%(ext)s')

        cmd = [sys.executable, '-m', 'yt_dlp', '-o', out_template, '--no-warnings']

        if media_type == 'audio':
            cmd += ['-x', '--audio-format', 'mp3', url]
        elif media_type == 'image':
            cmd += ['--skip-download', '--write-thumbnail', '--convert-thumbnails', 'jpg', url]
        else:
            cmd += ['-f', 'best', url]

        import subprocess
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120, cwd=out_dir)
        if result.returncode != 0:
            err = result.stderr.strip() or 'Download failed'
            return jsonify({"error": err}), 400

        # Find the downloaded file
        import glob as _glob
        files = sorted(_glob.glob(os.path.join(out_dir, f'{token}_*')))
        if not files:
            return jsonify({"error": "No output file found"}), 500

        filepath = files[0]
        filename = os.path.basename(filepath)
        # Remove token prefix for clean download name
        clean_name = filename.replace(f'{token}_', '', 1)
        ext = clean_name.rsplit('.', 1)[-1] if '.' in clean_name else 'mp4'

        return send_file(filepath, as_attachment=True, download_name=clean_name,
                        mimetype={'mp4': 'video/mp4', 'mp3': 'audio/mpeg', 'jpg': 'image/jpeg', 'png': 'image/png'}.get(ext, 'application/octet-stream'))
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/media/pdf-converter', methods=['POST'])
def api_pdf_converter():
    try:
        direction = request.form.get('direction', 'images-to-pdf')
        if direction == 'images-to-pdf':
            files = request.files.getlist('images')
            if not files:
                return jsonify({"error": "No images uploaded"}), 400
            import img2pdf
            images_bytes = []
            for f in files:
                img = Image.open(f.stream).convert('RGB')
                buf = BytesIO()
                img.save(buf, format='JPEG', quality=95)
                images_bytes.append(buf.getvalue())
            pdf_bytes = img2pdf.convert(images_bytes)
            buf = BytesIO(pdf_bytes)
            buf.seek(0)
            return send_file(buf, mimetype='application/pdf', as_attachment=True, download_name='converted.pdf')
        else:
            file = request.files.get('pdf')
            if not file:
                return jsonify({"error": "No PDF uploaded"}), 400
            from pdf2image import convert_from_bytes
            fmt = request.form.get('output_format', 'png')
            file_bytes = file.read()
            images = convert_from_bytes(file_bytes)
            zip_buf = BytesIO()
            with zipfile.ZipFile(zip_buf, 'w') as zf:
                for i, img in enumerate(images):
                    buf = BytesIO()
                    img.save(buf, format=fmt.upper())
                    zf.writestr(f'page_{i+1}.{fmt.lower()}', buf.getvalue())
            zip_buf.seek(0)
            return send_file(zip_buf, mimetype='application/zip', as_attachment=True, download_name='pdf_pages.zip')
    except ImportError as e:
        return jsonify({"error": f"Missing dependency: {e}. Run: pip install img2pdf pdf2image"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/media/image-converter', methods=['POST'])
def api_image_converter():
    try:
        file = request.files.get('image')
        if not file:
            return jsonify({"error": "No image uploaded"}), 400
        target = request.form.get('format', 'png').lower()
        quality = int(request.form.get('quality', 90))
        img = Image.open(file.stream)
        if target in ('jpg', 'jpeg') and img.mode in ('RGBA', 'P'):
            img = img.convert('RGB')
        buf = BytesIO()
        fmt_map = {'jpg': 'JPEG', 'jpeg': 'JPEG', 'png': 'PNG', 'webp': 'WEBP', 'bmp': 'BMP', 'gif': 'GIF', 'ico': 'ICO'}
        save_fmt = fmt_map.get(target, 'PNG')
        save_kwargs = {'format': save_fmt}
        if save_fmt == 'JPEG':
            save_kwargs['quality'] = quality
        elif save_fmt == 'WEBP':
            save_kwargs['quality'] = quality
        elif save_fmt == 'PNG':
            save_kwargs['optimize'] = True
        elif save_fmt == 'ICO':
            img = img.resize((max(1, min(256, img.width)), max(1, min(256, img.height))))
        img.save(buf, **save_kwargs)
        buf.seek(0)
        mime_map = {'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'png': 'image/png', 'webp': 'image/webp', 'bmp': 'image/bmp', 'gif': 'image/gif', 'ico': 'image/x-icon'}
        return send_file(buf, mimetype=mime_map.get(target, 'image/png'), as_attachment=True, download_name=f'converted.{target}')
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ============================================================
# PDF EDITOR API
# ============================================================
def _open_pdf(file, password=''):
    """Wrap uploaded file bytes for pikepdf compatibility."""
    import pikepdf
    return pikepdf.Pdf.open(BytesIO(file.read()), password=password or '')
@app.route('/api/media/pdf-info', methods=['POST'])
def api_pdf_info():
    try:
        import pikepdf
        file = request.files.get('pdf')
        if not file:
            return jsonify({"error": "No PDF uploaded"}), 400
        pdf_bytes = BytesIO(file.read())
        pdf = pikepdf.Pdf.open(pdf_bytes)
        info = {
            "pages": len(pdf.pages),
            "file_size": 0,
            "metadata": {},
            "encrypted": pdf.is_encrypted,
            "pdf_version": pdf.pdf_version,
        }
        meta = pdf.open_metadata()
        for k in ['dc:title', 'dc:creator', 'dc:subject', 'dc:description', 'pdf:Producer', 'pdf:Author']:
            val = meta.get(k, '')
            if val:
                info["metadata"][k.split(':')[-1]] = str(val)
        return jsonify(info)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/media/pdf-merge', methods=['POST'])
def api_pdf_merge():
    try:
        import pikepdf
        files = request.files.getlist('pdfs')
        if len(files) < 2:
            return jsonify({"error": "Upload at least 2 PDFs"}), 400
        merged = pikepdf.Pdf.new()
        for f in files:
            src = pikepdf.Pdf.open(BytesIO(f.read()))
            merged.pages.extend(src.pages)
            src.close()
        buf = BytesIO()
        merged.save(buf)
        buf.seek(0)
        return send_file(buf, mimetype='application/pdf', as_attachment=True, download_name='merged.pdf')
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/media/pdf-split', methods=['POST'])
def api_pdf_split():
    try:
        import pikepdf
        file = request.files.get('pdf')
        if not file:
            return jsonify({"error": "No PDF uploaded"}), 400
        mode = request.form.get('mode', 'all')  # all or range
        page_range = request.form.get('range', '')  # e.g. "1,3,5-7"
        pdf = _open_pdf(file)
        total = len(pdf.pages)

        if mode == 'range' and page_range:
            pages = []
            for part in page_range.split(','):
                part = part.strip()
                if '-' in part:
                    a, b = part.split('-', 1)
                    pages.extend(range(int(a) - 1, int(b)))
                else:
                    pages.append(int(part) - 1)
            extracted = pikepdf.Pdf.new()
            for p in pages:
                if 0 <= p < total:
                    extracted.pages.append(pdf.pages[p])
            buf = BytesIO()
            extracted.save(buf)
            buf.seek(0)
            return send_file(buf, mimetype='application/pdf', as_attachment=True, download_name='extracted.pdf')
        else:
            zip_buf = BytesIO()
            with zipfile.ZipFile(zip_buf, 'w') as zf:
                for i in range(total):
                    single = pikepdf.Pdf.new()
                    single.pages.append(pdf.pages[i])
                    page_buf = BytesIO()
                    single.save(page_buf)
                    zf.writestr(f'page_{i+1}.pdf', page_buf.getvalue())
            zip_buf.seek(0)
            return send_file(zip_buf, mimetype='application/zip', as_attachment=True, download_name='split_pages.zip')
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/media/pdf-compress', methods=['POST'])
def api_pdf_compress():
    try:
        import pikepdf
        file = request.files.get('pdf')
        if not file:
            return jsonify({"error": "No PDF uploaded"}), 400
        level = int(request.form.get('level', 6))  # 1-9, 9 = smallest
        orig_size = len(file.read())
        file.stream.seek(0)
        pdf = _open_pdf(file)
        buf = BytesIO()
        pdf.save(buf, compress_streams=True, stream_decode_level=pikepdf.StreamDecodeLevel.specialized,
                object_stream_mode=pikepdf.ObjectStreamMode.generate)
        pdf.close()
        buf.seek(0)
        new_size = buf.tell()
        return jsonify({
            "download_url": None,
            "original_size": orig_size,
            "compressed_size": new_size,
            "savings_percent": round((1 - new_size / orig_size) * 100, 1) if orig_size > 0 else 0
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/media/pdf-compress-download', methods=['POST'])
def api_pdf_compress_download():
    try:
        import pikepdf
        file = request.files.get('pdf')
        if not file:
            return jsonify({"error": "No PDF uploaded"}), 400
        pdf = _open_pdf(file)
        buf = BytesIO()
        pdf.save(buf, compress_streams=True, stream_decode_level=pikepdf.StreamDecodeLevel.specialized,
                object_stream_mode=pikepdf.ObjectStreamMode.generate)
        buf.seek(0)
        return send_file(buf, mimetype='application/pdf', as_attachment=True, download_name='compressed.pdf')
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/media/pdf-rotate', methods=['POST'])
def api_pdf_rotate():
    try:
        import pikepdf
        file = request.files.get('pdf')
        if not file:
            return jsonify({"error": "No PDF uploaded"}), 400
        angle = int(request.form.get('angle', 90))
        pages_str = request.form.get('pages', 'all')
        pdf = _open_pdf(file)
        total = len(pdf.pages)

        if pages_str == 'all':
            target_pages = range(total)
        else:
            target_pages = []
            for part in pages_str.split(','):
                part = part.strip()
                if '-' in part:
                    a, b = part.split('-', 1)
                    target_pages.extend(range(int(a) - 1, int(b)))
                else:
                    target_pages.append(int(part) - 1)

        for i in target_pages:
            if 0 <= i < total:
                current = pdf.pages[i].Rotate or 0
                pdf.pages[i].Rotate = (current + angle) % 360

        buf = BytesIO()
        pdf.save(buf)
        buf.seek(0)
        return send_file(buf, mimetype='application/pdf', as_attachment=True, download_name='rotated.pdf')
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/media/pdf-watermark', methods=['POST'])
def api_pdf_watermark():
    try:
        import pikepdf
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.units import inch
        from reportlab.lib.colors import HexColor

        file = request.files.get('pdf')
        if not file:
            return jsonify({"error": "No PDF uploaded"}), 400

        text = request.form.get('text', 'CONFIDENTIAL')
        color = request.form.get('color', '#ff0000')
        opacity = float(request.form.get('opacity', 30)) / 100

        # Create watermark PDF
        wm_buf = BytesIO()
        c = canvas.Canvas(wm_buf, pagesize=letter)
        c.setFillColor(HexColor(color), alpha=opacity)
        c.setFont("Helvetica-Bold", 50)
        c.saveState()
        c.translate(300, 400)
        c.rotate(45)
        c.drawString(-180, 0, text)
        c.restoreState()
        c.save()

        wm_buf.seek(0)
        watermark = pikepdf.Pdf.open(wm_buf)
        pdf = _open_pdf(file)

        wm_page = watermark.pages[0]
        for page in pdf.pages:
            page.add_overlay(pikepdf.Page(wm_page).as_form_xobject())

        buf = BytesIO()
        pdf.save(buf)
        buf.seek(0)
        return send_file(buf, mimetype='application/pdf', as_attachment=True, download_name='watermarked.pdf')
    except ImportError:
        return jsonify({"error": "reportlab not installed. Run: pip install reportlab"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/media/pdf-preview-page', methods=['POST'])
def api_pdf_preview_page():
    try:
        from pdf2image import convert_from_bytes
        file = request.files.get('pdf')
        if not file:
            return jsonify({"error": "No PDF uploaded"}), 400
        page_num = int(request.form.get('page', 0))
        pdf_bytes = file.read()
        images = convert_from_bytes(pdf_bytes, first_page=page_num + 1, last_page=page_num + 1, dpi=150)
        if not images:
            return jsonify({"error": "Page not found"}), 400
        buf = BytesIO()
        images[0].save(buf, format='PNG')
        buf.seek(0)
        b64 = base64.b64encode(buf.read()).decode()
        return jsonify({
            "image": f"data:image/png;base64,{b64}",
            "width": images[0].width,
            "height": images[0].height
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/media/pdf-overlay-text', methods=['POST'])
def api_pdf_overlay_text():
    try:
        import pikepdf
        from reportlab.pdfgen import canvas as rl_canvas
        from reportlab.lib.pagesizes import letter, A4
        from reportlab.lib.colors import HexColor

        file = request.files.get('pdf')
        if not file:
            return jsonify({"error": "No PDF uploaded"}), 400

        annotations = json.loads(request.form.get('annotations', '[]'))
        page_num = int(request.form.get('page', 0))

        pdf = _open_pdf(file)

        if page_num >= len(pdf.pages):
            return jsonify({"error": "Page out of range"}), 400

        # Get page dimensions
        page = pdf.pages[page_num]
        mediabox = page.MediaBox if '/MediaBox' in page else [0, 0, 612, 792]
        pw = float(mediabox[2]) - float(mediabox[0])
        ph = float(mediabox[3]) - float(mediabox[1])

        # Create overlay PDF with text
        buf = BytesIO()
        c = rl_canvas.Canvas(buf, pagesize=(pw, ph))

        for ann in annotations:
            x = float(ann.get('x', 0))
            y = float(ann.get('y', 0))
            text = ann.get('text', '')
            font_size = float(ann.get('fontSize', 12))
            color = ann.get('color', '#000000')
            font = ann.get('font', 'Helvetica')
            bold = ann.get('bold', False)
            italic = ann.get('italic', False)

            if not text.strip():
                continue

            # Build font name
            if bold and italic:
                font = font + '-BoldOblique'
            elif bold:
                font = font + '-Bold'
            elif italic:
                font = font + '-Oblique'

            c.setFillColor(HexColor(color))
            c.setFont(font, font_size)
            # Convert from top-left origin (preview) to bottom-left (PDF)
            py = ph - y - font_size
            c.drawString(x, py, text)

        c.save()
        buf.seek(0)

        overlay = pikepdf.Pdf.open(buf)
        overlay_page = overlay.pages[0]
        page.add_overlay(pikepdf.Page(overlay_page).as_form_xobject())

        out = BytesIO()
        pdf.save(out)
        out.seek(0)
        return send_file(out, mimetype='application/pdf', as_attachment=True, download_name='annotated.pdf')
    except ImportError as e:
        return jsonify({"error": f"Missing dependency: {e}"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/media/pdf-remove-watermark', methods=['POST'])
def api_pdf_remove_watermark():
    try:
        import pikepdf
        file = request.files.get('pdf')
        if not file:
            return jsonify({"error": "No PDF uploaded"}), 400
        keyword = request.form.get('keyword', '').strip()

        pdf = _open_pdf(file)

        # Detect repeated XObjects across pages (watermark signature)
        xobj_usage = {}
        for page in pdf.pages:
            try:
                xobjs = page.Resources.get('/XObject', {})
                if xobjs:
                    for name in list(xobjs.keys()):
                        xobj_usage[str(name)] = xobj_usage.get(str(name), 0) + 1
            except Exception:
                continue

        watermark_names = {n for n, c in xobj_usage.items() if c >= 2}
        pages_cleaned = 0

        if watermark_names:
            for page in pdf.pages:
                try:
                    xobjs = page.Resources.get('/XObject', {})
                    if xobjs:
                        to_del = [k for k in list(xobjs.keys()) if str(k) in watermark_names]
                        for k in to_del:
                            del xobjs[k]
                            pages_cleaned += 1
                except Exception:
                    continue

        buf = BytesIO()
        pdf.save(buf)
        buf.seek(0)

        return send_file(
            buf, mimetype='application/pdf',
            as_attachment=True,
            download_name='nowatermark.pdf'
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/media/pdf-protect', methods=['POST'])
def api_pdf_protect():
    try:
        import pikepdf
        file = request.files.get('pdf')
        if not file:
            return jsonify({"error": "No PDF uploaded"}), 400
        password = request.form.get('password', '')
        if not password:
            return jsonify({"error": "Password required"}), 400

        pdf = _open_pdf(file)
        buf = BytesIO()
        pdf.save(buf, encryption=pikepdf.Encryption(owner=password, user=password, R=6))
        buf.seek(0)
        return send_file(buf, mimetype='application/pdf', as_attachment=True, download_name='protected.pdf')
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/media/pdf-unlock', methods=['POST'])
def api_pdf_unlock():
    try:
        import pikepdf
        file = request.files.get('pdf')
        if not file:
            return jsonify({"error": "No PDF uploaded"}), 400
        password = request.form.get('password', '')

        pdf = _open_pdf(file, password or '')
        buf = BytesIO()
        pdf.save(buf)
        buf.seek(0)
        return send_file(buf, mimetype='application/pdf', as_attachment=True, download_name='unlocked.pdf')
    except pikepdf.PasswordError:
        return jsonify({"error": "Incorrect password"}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/media/video-to-audio', methods=['POST'])
def api_video_to_audio():
    try:
        file = request.files.get('video')
        if not file:
            return jsonify({"error": "No video uploaded"}), 400
        ext = request.form.get('format', 'mp3')
        in_path = os.path.join(app.config['UPLOAD_FOLDER'], f"input_{secrets.token_hex(8)}{os.path.splitext(file.filename)[1]}")
        out_path = os.path.join(app.config['UPLOAD_FOLDER'], f"output_{secrets.token_hex(8)}.{ext}")
        file.save(in_path)
        import subprocess
        result = subprocess.run(['ffmpeg', '-i', in_path, '-vn', '-acodec', 'libmp3lame' if ext == 'mp3' else 'aac', '-y', out_path], capture_output=True, text=True, timeout=120)
        if result.returncode != 0:
            return jsonify({"error": f"FFmpeg error: {result.stderr}"}), 500
        return send_file(out_path, as_attachment=True, download_name=f'audio.{ext}')
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ============================================================
# TEXT TOOLS
# ============================================================
@app.route('/api/text/word-counter', methods=['POST'])
def api_word_counter():
    text = request.form.get('text', '')
    words = len(text.split()) if text.strip() else 0
    chars = len(text)
    chars_no_spaces = len(text.replace(' ', '').replace('\n', ''))
    sentences = len([s for s in text.replace('!', '.').replace('?', '.').split('.') if s.strip()])
    paragraphs = len([p for p in text.split('\n\n') if p.strip()])
    reading_time_min = max(1, round(words / 200))
    return jsonify({
        "words": words, "characters": chars, "characters_no_spaces": chars_no_spaces,
        "sentences": sentences, "paragraphs": paragraphs, "reading_time_minutes": reading_time_min,
        "lines": len(text.splitlines()) if text else 0
    })

@app.route('/api/text/case-converter', methods=['POST'])
def api_case_converter():
    text = request.form.get('text', '')
    from_case = request.form.get('from_case', 'auto')
    to_case = request.form.get('to_case', 'lowercase')
    result = text
    if to_case == 'uppercase': result = text.upper()
    elif to_case == 'lowercase': result = text.lower()
    elif to_case == 'title': result = text.title()
    elif to_case == 'sentence': result = '. '.join(s.capitalize().strip() for s in text.split('.'))
    elif to_case == 'snake': result = ''.join(c if c.isalnum() else ' ' for c in text).lower().replace(' ', '_').replace('__', '_').strip('_')
    elif to_case == 'camel':
        parts = ''.join(c if c.isalnum() else ' ' for c in text).split()
        result = parts[0].lower() + ''.join(p.capitalize() for p in parts[1:]) if parts else ''
    elif to_case == 'pascal':
        parts = ''.join(c if c.isalnum() else ' ' for c in text).split()
        result = ''.join(p.capitalize() for p in parts) if parts else ''
    elif to_case == 'kebab': result = ''.join(c if c.isalnum() else ' ' for c in text).lower().replace(' ', '-').replace('--', '-').strip('-')
    elif to_case == 'alternating': result = ''.join(c.upper() if i % 2 else c.lower() for i, c in enumerate(text))
    elif to_case == 'reverse': result = text[::-1]
    return jsonify({"result": result})

@app.route('/api/text/diff', methods=['POST'])
def api_text_diff():
    text1 = request.form.get('text1', '').splitlines()
    text2 = request.form.get('text2', '').splitlines()
    # Simple LCS-based diff
    m, n = len(text1), len(text2)
    dp = [[0]*(n+1) for _ in range(m+1)]
    for i in range(m):
        for j in range(n):
            if text1[i] == text2[j]:
                dp[i+1][j+1] = dp[i][j] + 1
            else:
                dp[i+1][j+1] = max(dp[i][j+1], dp[i+1][j])
    diff = []
    i, j = m, n
    while i > 0 or j > 0:
        if i > 0 and j > 0 and text1[i-1] == text2[j-1]:
            diff.insert(0, {"type": "same", "line": text1[i-1], "num1": i, "num2": j})
            i -= 1; j -= 1
        elif j > 0 and (i == 0 or dp[i][j-1] >= dp[i-1][j]):
            diff.insert(0, {"type": "added", "line": text2[j-1], "num1": i, "num2": j})
            j -= 1
        else:
            diff.insert(0, {"type": "removed", "line": text1[i-1], "num1": i, "num2": j+1})
            i -= 1
    return jsonify({"diff": diff})

@app.route('/api/text/lorem', methods=['POST'])
def api_lorem():
    paragraphs = int(request.form.get('paragraphs', 3))
    words_per_para = int(request.form.get('words', 50))
    lorem_words = "lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod tempor incididunt ut labore et dolore magna aliqua ut enim ad minim veniam quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat duis aute irure dolor in reprehenderit in voluptate velit esse cillum dolore eu fugiat nulla pariatur excepteur sint occaecat cupidatat non proident sunt in culpa qui officia deserunt mollit anim id est laborum".split()
    import random
    result = []
    for _ in range(paragraphs):
        para = ' '.join(random.choice(lorem_words) for _ in range(words_per_para))
        result.append(para.capitalize() + '.')
    return jsonify({"text": '\n\n'.join(result)})


@app.route('/api/text/markdown-export', methods=['POST'])
def api_markdown_export():
    try:
        md_text = request.form.get('markdown', '')
        fmt = request.form.get('format', 'pdf')
        title = request.form.get('title', 'Document')

        import markdown as md_lib
        html = md_lib.markdown(md_text, extensions=['extra', 'codehilite', 'tables', 'toc'])

        if fmt == 'docx':
            from docx import Document
            from docx.shared import Pt, Inches
            doc = Document()
            style = doc.styles['Normal']
            style.font.size = Pt(11)
            style.font.name = 'Calibri'

            for line in md_text.split('\n'):
                if line.startswith('# '):
                    p = doc.add_heading(line[2:], level=1)
                elif line.startswith('## '):
                    p = doc.add_heading(line[3:], level=2)
                elif line.startswith('### '):
                    p = doc.add_heading(line[4:], level=3)
                elif line.startswith('- '):
                    doc.add_paragraph(line[2:], style='List Bullet')
                elif line.startswith('1. '):
                    doc.add_paragraph(line[3:], style='List Number')
                elif line.startswith('> '):
                    p = doc.add_paragraph(line[2:])
                    p.paragraph_format.left_indent = Inches(0.5)
                    run = p.runs[0]
                    run.italic = True
                elif line.strip() == '---':
                    doc.add_paragraph('_' * 60)
                elif line.strip():
                    doc.add_paragraph(line)

            buf = BytesIO()
            doc.save(buf)
            buf.seek(0)
            return send_file(buf, mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                            as_attachment=True, download_name=f'{title}.docx')
        else:
            full_html = f'''<!DOCTYPE html><html><head><meta charset="utf-8">
            <style>
                body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; max-width: 800px; margin: 40px auto; padding: 0 20px; line-height: 1.7; color: #1a1a1a; }}
                h1 {{ border-bottom: 2px solid #e5e7eb; padding-bottom: 8px; }}
                h2 {{ border-bottom: 1px solid #f3f4f6; padding-bottom: 6px; }}
                pre {{ background: #f3f4f6; padding: 16px; border-radius: 8px; overflow-x: auto; }}
                code {{ background: #f3f4f6; padding: 2px 6px; border-radius: 4px; font-size: 0.9em; }}
                blockquote {{ border-left: 4px solid #d946ef; padding-left: 16px; margin-left: 0; color: #666; font-style: italic; }}
                table {{ border-collapse: collapse; width: 100%; }}
                th, td {{ border: 1px solid #e5e7eb; padding: 8px 12px; text-align: left; }}
                a {{ color: #d946ef; }}
                img {{ max-width: 100%; border-radius: 8px; }}
                @media print {{ body {{ margin: 0; }} }}
            </style></head><body>{html}</body></html>'''
            buf = BytesIO(full_html.encode('utf-8'))
            buf.seek(0)
            return send_file(buf, mimetype='text/html', as_attachment=True, download_name=f'{title}.html')
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ============================================================
# DEVELOPER TOOLS
# ============================================================
@app.route('/api/dev/json-formatter', methods=['POST'])
def api_json_formatter():
    text = request.form.get('json', '')
    action = request.form.get('action', 'format')
    try:
        data = json.loads(text)
        if action == 'minify':
            formatted = json.dumps(data, indent=None, separators=(',', ':'), sort_keys=False)
        else:
            formatted = json.dumps(data, indent=2, sort_keys=(action == 'sort'))
        return jsonify({"result": formatted, "valid": True})
    except json.JSONDecodeError as e:
        return jsonify({"error": str(e), "valid": False}), 400

@app.route('/api/dev/url-encoder', methods=['POST'])
def api_url_encoder():
    import urllib.parse
    text = request.form.get('text', '')
    action = request.form.get('action', 'encode')
    if action == 'encode':
        result = urllib.parse.quote(text, safe='')
    else:
        result = urllib.parse.unquote(text)
    return jsonify({"result": result})

@app.route('/api/dev/base64', methods=['POST'])
def api_base64():
    text = request.form.get('text', '')
    action = request.form.get('action', 'encode')
    if action == 'encode':
        result = base64.b64encode(text.encode()).decode()
    else:
        try:
            result = base64.b64decode(text.encode()).decode()
        except Exception:
            try:
                result = base64.b64decode(text.encode() + b'==').decode()
            except Exception as e:
                return jsonify({"error": f"Invalid Base64: {e}"}), 400
    return jsonify({"result": result})

@app.route('/api/dev/hash', methods=['POST'])
def api_hash():
    import hashlib
    text = request.form.get('text', '')
    algo = request.form.get('algorithm', 'sha256')
    h = hashlib.new(algo, text.encode())
    return jsonify({"hash": h.hexdigest()})


# ============================================================
# UTILITY TOOLS
# ============================================================
@app.route('/api/utility/qr', methods=['POST'])
def api_qr():
    text = request.form.get('text', '')
    if not text:
        return jsonify({"error": "No text provided"}), 400
    size = int(request.form.get('size', 300))
    qr = qrcode_lib.QRCode(version=1, box_size=10, border=2)
    qr.add_data(text)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert('RGB')
    img = img.resize((size, size), Image.NEAREST)
    buf = BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    b64 = base64.b64encode(buf.read()).decode()
    return jsonify({"image": f"data:image/png;base64,{b64}"})

@app.route('/api/utility/password', methods=['POST'])
def api_password():
    length = int(request.form.get('length', 16))
    use_upper = request.form.get('upper', 'true') == 'true'
    use_lower = request.form.get('lower', 'true') == 'true'
    use_digits = request.form.get('digits', 'true') == 'true'
    use_symbols = request.form.get('symbols', 'false') == 'true'
    chars = ''
    if use_lower: chars += string.ascii_lowercase
    if use_upper: chars += string.ascii_uppercase
    if use_digits: chars += string.digits
    if use_symbols: chars += '!@#$%^&*()_+-=[]{}|;:,.<>?'
    if not chars:
        return jsonify({"error": "Select at least one character type"}), 400
    pwd = ''.join(secrets.choice(chars) for _ in range(length))
    strength = 'weak' if length < 10 else 'medium' if length < 15 else 'strong'
    return jsonify({"password": pwd, "length": length, "strength": strength})

@app.route('/api/utility/convert', methods=['POST'])
def api_unit_convert():
    try:
        value = float(request.form.get('value', 0))
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid value. Please enter a number."}), 400
    from_unit = request.form.get('from_unit', 'm')
    to_unit = request.form.get('to_unit', 'ft')
    category = request.form.get('category', 'length')
    conversions = {
        'length': {'m': 1, 'km': 1000, 'cm': 0.01, 'mm': 0.001, 'ft': 0.3048, 'in': 0.0254, 'yd': 0.9144, 'mi': 1609.344},
        'weight': {'kg': 1, 'g': 0.001, 'mg': 0.000001, 'lb': 0.453592, 'oz': 0.0283495, 'ton': 1000},
        'temperature': None,  # special handling
        'volume': {'l': 1, 'ml': 0.001, 'gal': 3.78541, 'qt': 0.946353, 'pt': 0.473176, 'cup': 0.236588, 'fl_oz': 0.0295735},
        'speed': {'m/s': 1, 'km/h': 0.277778, 'mph': 0.44704, 'knot': 0.514444},
    }
    if category == 'temperature':
        # Convert to celsius first
        if from_unit == 'c': celsius = value
        elif from_unit == 'f': celsius = (value - 32) * 5 / 9
        else: celsius = value - 273.15  # kelvin
        if to_unit == 'c': result = celsius
        elif to_unit == 'f': result = celsius * 9 / 5 + 32
        else: result = celsius + 273.15
    else:
        cat = conversions.get(category)
        if not cat:
            return jsonify({"error": f"Invalid category: {category}"}), 400
        result = value * cat[from_unit] / cat[to_unit]
    return jsonify({"result": round(result, 6), "from_unit": from_unit, "to_unit": to_unit, "value": value})

@app.route('/api/utility/age', methods=['POST'])
def api_age():
    from datetime import date
    birth = request.form.get('birth_date', '')
    end = request.form.get('end_date', date.today().isoformat())
    try:
        birth_date = datetime.strptime(birth, '%Y-%m-%d').date()
        end_date = datetime.strptime(end, '%Y-%m-%d').date()
    except ValueError:
        return jsonify({"error": "Invalid date format. Use YYYY-MM-DD"}), 400
    years = end_date.year - birth_date.year
    months = end_date.month - birth_date.month
    days = end_date.day - birth_date.day
    if days < 0:
        months -= 1
        prev_month = end_date.replace(day=1)
        from calendar import monthrange
        days += monthrange(prev_month.year, prev_month.month)[1]
    if months < 0:
        years -= 1
        months += 12
    total_days = (end_date - birth_date).days
    total_months = years * 12 + months
    return jsonify({"years": years, "months": months, "days": days, "total_days": total_days, "total_months": total_months})


# ============================================================
# RUN
# ============================================================
if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('DEBUG', 'false').lower() == 'true'
    app.run(debug=debug, port=port, host='0.0.0.0')
