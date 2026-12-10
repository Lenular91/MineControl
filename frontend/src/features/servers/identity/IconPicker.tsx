import { ImagePlus, X } from "lucide-react";
import { useCallback, useEffect, useId, useRef, useState } from "react";

import { Button } from "@/components/ui/button";

const VIEW = 160; // the cropping square on screen, in CSS pixels
const OUTPUT = 256; // sent to MineControl, which makes it 64 x 64
const MAX_ZOOM = 4;

interface Crop {
  image: HTMLImageElement;
  zoom: number;
  /** Centre of the kept square, in the picture's pixels. */
  x: number;
  y: number;
}

/** The kept square of the picture, kept inside it. */
function square({ image, zoom, x, y }: Crop) {
  const side = Math.min(image.naturalWidth, image.naturalHeight) / zoom;
  const left = Math.min(Math.max(x - side / 2, 0), image.naturalWidth - side);
  const top = Math.min(Math.max(y - side / 2, 0), image.naturalHeight - side);
  return { left, top, side };
}

function draw(canvas: HTMLCanvasElement, crop: Crop, size: number) {
  canvas.width = size;
  canvas.height = size;
  const context = canvas.getContext("2d");
  if (!context) return;
  const { left, top, side } = square(crop);
  // Small pixel art stays sharp; photos are smoothed.
  context.imageSmoothingEnabled = side > size;
  context.clearRect(0, 0, size, size);
  context.drawImage(crop.image, left, top, side, side, 0, 0, size, size);
}

interface IconPickerProps {
  /** The cropped square as a PNG, or null once removed. */
  onChange: (picture: Blob | null) => void;
}

/** Choose a picture, keep a square of it (drag, zoom), see the result (ADR 0040). */
export function IconPicker({ onChange }: IconPickerProps) {
  const inputId = useId();
  const [crop, setCrop] = useState<Crop | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const view = useRef<HTMLCanvasElement>(null);
  const drag = useRef<{ x: number; y: number } | null>(null);

  useEffect(() => {
    if (crop && view.current) draw(view.current, crop, VIEW * 2); // sharp on high-density screens
  }, [crop]);
  useEffect(
    () => () => {
      if (preview) URL.revokeObjectURL(preview);
    },
    [preview],
  );

  const emit = useCallback(
    (current: Crop) => {
      const canvas = document.createElement("canvas");
      draw(canvas, current, OUTPUT);
      canvas.toBlob((blob) => {
        if (!blob) return;
        setPreview(URL.createObjectURL(blob));
        onChange(blob);
      }, "image/png");
    },
    [onChange],
  );

  const open = (file: File) => {
    setError(null);
    const url = URL.createObjectURL(file);
    const image = new Image();
    image.onload = () => {
      URL.revokeObjectURL(url);
      const next = { image, zoom: 1, x: image.naturalWidth / 2, y: image.naturalHeight / 2 };
      setCrop(next);
      emit(next);
    };
    image.onerror = () => {
      URL.revokeObjectURL(url);
      setError("Cette image ne peut pas être lue : choisissez un PNG, un JPEG, un WebP ou un GIF.");
    };
    image.src = url;
  };

  const remove = () => {
    setCrop(null);
    setPreview(null);
    onChange(null);
  };

  return (
    <div className="space-y-3">
      <input
        id={inputId}
        type="file"
        accept="image/png,image/jpeg,image/webp,image/gif"
        aria-label="Image de l'icône"
        className="sr-only"
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) open(file);
          event.target.value = ""; // the same file can be chosen again
        }}
      />
      {crop ? (
        <div className="flex flex-wrap items-start gap-4">
          <canvas
            ref={view}
            aria-label="Recadrage : faites glisser l'image"
            role="img"
            className="size-40 cursor-grab touch-none rounded-md border bg-zinc-900 [image-rendering:auto] active:cursor-grabbing"
            onPointerDown={(event) => {
              event.currentTarget.setPointerCapture(event.pointerId);
              drag.current = { x: event.clientX, y: event.clientY };
            }}
            onPointerMove={(event) => {
              const start = drag.current;
              if (!start) return;
              drag.current = { x: event.clientX, y: event.clientY };
              setCrop((current) => {
                if (!current) return current;
                const { side, left, top } = square(current);
                const scale = side / VIEW;
                return {
                  ...current,
                  x: left + side / 2 - (event.clientX - start.x) * scale,
                  y: top + side / 2 - (event.clientY - start.y) * scale,
                };
              });
            }}
            onPointerUp={() => {
              drag.current = null;
              emit(crop);
            }}
          />
          <div className="space-y-3">
            {preview && (
              <img
                src={preview}
                alt="Icône recadrée"
                className="size-16 rounded-sm border [image-rendering:pixelated]"
              />
            )}
            <label className="block space-y-1 text-xs text-muted-foreground">
              <span>Zoom</span>
              <input
                type="range"
                min={1}
                max={MAX_ZOOM}
                step={0.1}
                value={crop.zoom}
                className="block w-40 accent-primary"
                onChange={(event) => {
                  const next = { ...crop, zoom: Number(event.target.value) };
                  setCrop(next);
                  emit(next);
                }}
              />
            </label>
            <div className="flex flex-wrap gap-2">
              <Button type="button" size="sm" variant="outline" asChild>
                <label htmlFor={inputId} className="cursor-pointer">
                  <ImagePlus />
                  Autre image
                </label>
              </Button>
              <Button type="button" size="sm" variant="ghost" onClick={remove}>
                <X />
                Enlever
              </Button>
            </div>
          </div>
        </div>
      ) : (
        <Button type="button" size="sm" variant="outline" asChild>
          <label htmlFor={inputId} className="cursor-pointer">
            <ImagePlus />
            Choisir une image
          </label>
        </Button>
      )}
      {error && (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}
