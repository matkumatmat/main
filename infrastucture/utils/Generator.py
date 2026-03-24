import os
import io
import uuid
import tempfile
import shutil
import img2pdf
import pandas as pd
import plotly.io as pio
from pathlib import Path
from typing import Any, List, Optional, Union
from datetime import datetime

# Utility sederhana untuk sanitize filename
def sanitize_filename(filename: str) -> str:
    # Hapus karakter berbahaya dan spasi
    safe = "".join(c for c in filename if c.isalnum() or c in ('-', '_')).rstrip()
    return safe if safe else "unnamed"

class DocumentGenerator:
    def __init__(self, temp_dir: Optional[str] = None):
        # Gunakan folder temporary sistem kalau tidak ditentukan
        if temp_dir:
            self.temp_dir = Path(temp_dir)
            self.temp_dir.mkdir(exist_ok=True)
        else:
            self.temp_dir = Path(tempfile.gettempdir()) / "doc_generator"
            self.temp_dir.mkdir(exist_ok=True)

    def generate(self, format: str, **kwargs) -> bytes:
        """
        Generate document dan return dalam bentuk bytes.
        Tidak menyimpan file permanen di disk (lebih aman untuk server).
        """
        if format == "pdf":
            return self._generate_pdf_bytes(**kwargs)
        elif format == "xlsx":
            return self._generate_xlsx_bytes(**kwargs)
        elif format == "csv":
            return self._generate_csv_bytes(**kwargs)
        elif format == "json":
            return self._generate_json_bytes(**kwargs)
        else:
            raise ValueError(f"Format {format} tidak didukung")

    def save_to_disk(self, content: bytes, filename: str) -> str:
        """
        Hanya gunakan ini jika memang perlu menyimpan file permanen.
        Return path absolut file.
        """
        safe_name = sanitize_filename(filename)
        unique_name = f"{uuid.uuid4()}_{safe_name}"
        filepath = self.temp_dir / unique_name
        
        with open(filepath, "wb") as f:
            f.write(content)
        
        return str(filepath)

    def cleanup_old_files(self, max_age_hours: int = 1):
        """
        Hapus file lama di temp_dir untuk hemat disk space.
        Jalankan ini secara berkala (cronjob/background task).
        """
        now = datetime.now().timestamp()
        for file in self.temp_dir.glob("*"):
            if file.is_file():
                age = now - file.stat().st_mtime
                if age > (max_age_hours * 3600):
                    file.unlink()

    # --- INTERNAL GENERATORS (RETURN BYTES) ---

    def _generate_pdf_bytes(self, images: Optional[List[str]] = None, 
                            figures: Optional[List[Any]] = None, 
                            **kwargs) -> bytes:
        """
        Support 2 mode:
        1. Dari list path gambar (img2pdf)
        2. Dari list Plotly figures (direct export)
        """
        temp_files = []
        try:
            if images:
                # Mode 1: Gabung gambar existing
                # Pastikan path aman
                safe_images = [str(Path(p).resolve()) for p in images if Path(p).exists()]
                return img2pdf.convert(safe_images)

            elif figures:
                # Mode 2: Convert Plotly Fig langsung ke PDF bytes (Lebih efisien)
                # Note: Kaleido harus terinstall di server
                pdf_bytes = io.BytesIO()
                # Gabung banyak figure jadi 1 PDF butuh logic tambahan, 
                # biasanya per figure jadi 1 PDF atau convert fig -> png dulu -> img2pdf
                # Di sini contoh 1 figure = 1 PDF
                if len(figures) == 1:
                    figures[0].write_image(format="pdf", engine="kaleido")
                    return pdf_bytes.getvalue()
                else:
                    # Kalau banyak figure, convert dulu ke PNG temp -> img2pdf
                    temp_pngs = []
                    for i, fig in enumerate(figures):
                        tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
                        fig.write_image(format="png", engine="kaleido", scale=2)
                        # Plotly write_image butuh path atau bytes, 
                        # untuk img2pdf kita butuh path file
                        fig_path = f"{self.temp_dir}/{uuid.uuid4()}.png"
                        fig.write_image(fig_path, engine="kaleido", scale=2)
                        temp_pngs.append(fig_path)
                        temp_files.append(fig_path)
                    
                    return img2pdf.convert(temp_pngs)
            else:
                raise ValueError("Harus menyediakan 'images' atau 'figures'")
        
        finally:
            # Cleanup temp files jika ada
            for f in temp_files:
                if os.path.exists(f):
                    os.unlink(f)

    def _generate_xlsx_bytes(self,  pd.DataFrame, **kwargs) -> bytes:
        buffer = io.BytesIO()
        sheet_name = kwargs.get("sheet_name", "Sheet1")
        data.to_excel(buffer, sheet_name=sheet_name, index=False)
        return buffer.getvalue()

    def _generate_csv_bytes(self,  pd.DataFrame, **kwargs) -> bytes:
        buffer = io.BytesIO()
        delimiter = kwargs.get("delimiter", ",")
        encoding = kwargs.get("encoding", "utf-8")
        data.to_csv(buffer, index=False, sep=delimiter, encoding=encoding)
        return buffer.getvalue()

    def _generate_json_bytes(self,  dict, **kwargs) -> bytes:
        import json
        indent = kwargs.get("indent", 2)
        json_str = json.dumps(data, indent=indent, ensure_ascii=False)
        return json_str.encode("utf-8")