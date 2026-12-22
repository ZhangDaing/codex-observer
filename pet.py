"""Original vector mascot, drawn in a 200-unit square."""
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtGui import QPixmap,QPainter
from PySide6.QtCore import Qt

def portrait(state=0,violet=False):
    ink="#23304c"
    c,d,a=("#c9b4ff","#7858ba","#f7efff") if violet else ("#86e7d1","#188b91","#edfff7")
    eyes=[
        '<ellipse rx="9" ry="14" fill="url(#iris)"/><circle cx="-3" cy="-6" r="3" fill="white" stroke="none"/><path d="M-12 -11 Q-5 -18 7 -12"/>',
        '<path d="M-10 -5 L8 0 M-7 0 Q0 14 6 0" fill="'+d+'"/>',
        '<circle r="12" fill="white"/><circle r="6" fill="'+ink+'"/>',
        '<path d="M-10 3 Q-1 -11 10 2" fill="none"/>',
        '<path d="M-9 -8 L6 0 L-9 7" fill="none"/>'][state]
    mouth=['M93 123 Q100 129 107 123','M93 123 Q100 135 107 123Z','M95 124 a5 6 0 1 0 10 0 a5 6 0 1 0 -10 0','M89 121 Q100 145 111 121Z','M90 122 Q95 129 100 123 Q105 129 110 122'][state]
    def pair(body):
        return body+'<g transform="translate(200 0) scale(-1 1)">'+body+'</g>'
    svg=f"""<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200">
    <defs><linearGradient id="hair" x2="0" y2="1"><stop stop-color="{a}"/><stop offset=".65" stop-color="{c}"/><stop offset="1" stop-color="{d}"/></linearGradient>
    <linearGradient id="iris" x2="0" y2="1"><stop stop-color="{ink}"/><stop offset="1" stop-color="{d}"/></linearGradient></defs>
    <ellipse cx="100" cy="187" rx="70" ry="8" fill="#14223e" opacity=".2"/>
    <g stroke="{ink}" stroke-width="4" stroke-linejoin="round" stroke-linecap="round" fill="{c}">
    <path d="M117 171 Q153 176 168 140 L173 150 190 137 Q184 188 121 184Z"/>
    <path fill="url(#hair)" d="M31 106 Q10 16 98 25 Q187 16 170 108 Q183 152 161 169 L156 155 Q117 186 40 160 L28 170 Q18 144 31 106Z"/>
    {pair('<path fill="#ffcf78" d="M48 55 Q16 40 37 10 Q38 29 65 34Z"/><path d="M33 85 L8 71 Q11 103 33 106Z"/>')}
    <path fill="{ink}" d="M60 183 L68 135 H132 L141 183 Q101 192 60 183Z"/>
    <path fill="{a}" d="M44 91 C37 164 165 161 156 91 L140 52 72 51Z"/>
    {pair('<path fill="url(#hair)" d="M50 62 Q22 79 46 143 L57 127 53 89Z"/><ellipse cx="61" cy="121" rx="10" ry="5" stroke="none" fill="#ffb4a8"/><g transform="translate(72 105)">'+eyes+'</g>')}
    <path d="{mouth}" fill="#ff9896" stroke-width="3"/>
    <path fill="url(#hair)" d="M32 88 Q22 31 87 26 Q72 5 111 8 Q94 12 101 25 Q176 22 169 94 L144 82 146 92 Q119 81 110 57 Q102 83 80 91 L83 74 Q67 91 32 88Z"/>
    <path stroke="white" stroke-width="7" d="M55 54 L62 49 M73 44 L76 43"/>
    <path fill="#ffda80" stroke-width="3" d="M143 49 L148 61 159 65 148 69 143 81 138 69 127 65 138 61Z"/>
    <path d="M67 142 L100 152 133 142 131 157 100 169 68 157Z"/>
    <path fill="#ffdf88" d="M100 150 l10 11 -10 11 -10 -11Z"/>
    {pair('<ellipse cx="62" cy="167" rx="15" ry="13" fill="#fffaf2"/><path d="M54 165 v4 M61 163 v5" stroke-width="2"/>')}
    {('<path fill="white" d="M72 160 Q99 118 127 160"/><path d="M69 160 H131 Q125 191 100 187 Q74 186 69 160Z"/>') if state==1 else ''}
    {('<circle cx="171" cy="30" r="21" fill="#ffc153"/><path d="M171 19 v12 M171 40 v1" stroke-width="6"/>') if state==2 else ''}
    </g></svg>"""
    pm=QPixmap(400,400)
    pm.fill(Qt.transparent)
    p=QPainter(pm)
    QSvgRenderer(svg.encode()).render(p)
    p.end()
    return pm

