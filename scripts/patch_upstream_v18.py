import pathlib
import re
import sys

print("patch_upstream v18")

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
W = root / "Wobble" / "Wobble"


def rw(path, fn):
    t = path.read_text(encoding="utf-8-sig")
    n = fn(t)
    if n == t:
        sys.exit(f"PATCH FALLIDO: sin cambios en {path}")
    path.write_text(n, encoding="utf-8")
    print("parcheado:", path.relative_to(root))


# 1) Quitar la DLL propia de MonoGame de todos los csproj
ref = re.compile(r'\s*<Reference Include="MonoGame\.Framework">.*?</Reference>', re.S)
for p in root.rglob("*.csproj"):
    t = p.read_text(encoding="utf-8-sig")
    n = ref.sub("", t)
    if n != t:
        p.write_text(n, encoding="utf-8")
        print("csproj sin DLL propia:", p.relative_to(root))


# 2) Game(bool preferWayland) no existe en upstream: ctor sin argumentos
def wobblegame_common(t):
    t = t.replace(": base(preferWayland)", ": base()")
    return re.sub(
        r"(public abstract class WobbleGame : Game\s*\{)",
        r"\1\n        public bool WaylandVsync { get; set; } // PROVISIONAL: sin efecto fuera del fork\n",
        t,
        count=1,
    )


rw(W / "WobbleGame.cs", wobblegame_common)

# 3) Portapapeles en memoria
rw(
    W / "Platform" / "Linux" / "SdlClipboard.cs",
    lambda t: re.sub(
        r"public override string GetText\(\).*?;\s*public override void SetText\(string selectedText\).*?;",
        'private static string _text = "";\n'
        '        public override string GetText() => _text;\n\n'
        '        public override void SetText(string selectedText) => _text = selectedText ?? "";',
        t,
        flags=re.S,
    ),
)

# 4) Teclas solo del fork (AZERTY)
bad = "Asterisk|Squared|OemColon|OemCloseParenthesis|OemExclamationMark|Caret|DollarSign|PunctuatedU"
case = re.compile(r'\s*case Keys\.(?:%s):\s*(?:keyStr = "[^"]*";\s*)?return [^;]*;' % bad)


def keys(t):
    n, c = case.subn("", t)
    if c != 8:
        sys.exit(f"PATCH FALLIDO: se esperaban 8 'case' y hay {c}")
    return n


rw(W / "Helpers" / "XnaKeyHelper.cs", keys)

# 5) SpriteBatch.Draw(..., RectangleF, ...) extension
ext = W / "Graphics" / "SpriteBatchRectangleFExtensions.cs"
ext.write_text(
    '''using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using MonoGame.Extended;

namespace Wobble.Graphics
{
    public static class SpriteBatchRectangleFExtensions
    {
        public static void Draw(this SpriteBatch sb, Texture2D texture, RectangleF destination,
            Rectangle? source, Color color, float rotation, Vector2 origin, SpriteEffects effects, float layerDepth)
        {
            var sw = source?.Width ?? texture.Width;
            var sh = source?.Height ?? texture.Height;
            var scale = new Vector2(sw == 0 ? 0 : destination.Width / sw, sh == 0 ? 0 : destination.Height / sh);
            sb.Draw(texture, new Vector2(destination.X, destination.Y), source, color, rotation, origin, scale, effects, layerDepth);
        }
    }
}
''',
    encoding="utf-8",
)
print("creado:", ext.relative_to(root))

# 6) FileDropped compat
(W / "Platform" / "FileDropCompat.cs").write_text(
    '''using System;

namespace Wobble.Platform
{
    public static class FileDropCompat
    {
        public static event EventHandler<string> FileDropped { add { } remove { } }
    }
}
''',
    encoding="utf-8",
)
print("creado: Wobble/Wobble/Platform/FileDropCompat.cs")
drop = re.compile(r"(?:GameBase\.Game\.)?\bWindow\.FileDropped")
total = 0
for f in (root / "Quaver.Shared").rglob("*.cs"):
    t = f.read_text(encoding="utf-8-sig")
    n, c = drop.subn("Wobble.Platform.FileDropCompat.FileDropped", t)
    if c:
        f.write_text(n, encoding="utf-8")
        total += c
if total != 13:
    sys.exit(f"PATCH FALLIDO: se esperaban 13 usos de FileDropped y hay {total}")
print("FileDropped redirigido en", total, "sitios")
