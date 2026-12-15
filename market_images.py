"""Decode and re-encode bounded product photos, removing original metadata."""
import io,warnings
from PIL import Image,ImageOps
MAX_PHOTO=120*1024
MAX_STORE=12*1024*1024
MAX_ACCOUNT=1536*1024

def clean_photo(raw):
    if not raw or len(raw)>4*1024*1024:raise ValueError('Upload a JPEG, PNG or WebP under 4 MiB.')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error',Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as image:
                if image.format not in ('JPEG','PNG','WEBP') or image.width*image.height>12000000 or getattr(image,'n_frames',1)!=1:raise ValueError('Use a still JPEG, PNG or WebP under 12 megapixels.')
                image=ImageOps.exif_transpose(image)
                image.thumbnail((900,900))
                rgba=image.convert('RGBA')
                rgb=Image.new('RGB',rgba.size,'white');rgb.paste(rgba,mask=rgba.getchannel('A'))
                for size in (900,720,540,400,280):
                    rgb.thumbnail((size,size))
                    out=io.BytesIO();rgb.save(out,format='JPEG',quality=72,optimize=True)
                    if len(out.getvalue())<=MAX_PHOTO:return out.getvalue()
    except (OSError,ValueError,Image.DecompressionBombError,Image.DecompressionBombWarning) as exc:
        raise ValueError('Invalid or unsupported product photo.') from exc
    raise ValueError('Photo could not fit the beta storage limit.')
