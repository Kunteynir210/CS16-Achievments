from pathlib import Path
import math, wave, struct
A=Path('assets/achievements'); A.mkdir(parents=True,exist_ok=True)
# Each symbol is individually composed; shared frame keeps the collection coherent.
S={
'first':'<circle cx="48" cy="48" r="23"/><path d="M48 13v15M48 68v15M13 48h15M68 48h15"/><circle cx="48" cy="48" r="7" fill="#E5C978"/><path d="M48 48l19-18"/>',
'k100':'<path d="M25 67L48 19l23 48z"/><path d="M36 58h24M41 47h14M46 35h4"/><text x="48" y="82" font-size="10" text-anchor="middle" fill="#E5C978">100</text>',
'k1000':'<path d="M48 14l28 12v22c0 18-12 29-28 37-16-8-28-19-28-37V26z"/><path d="M32 47l10 10 23-25"/><text x="48" y="76" font-size="9" text-anchor="middle">1K</text>',
'k5000':'<path d="M48 12l8 17 19-4-9 17 14 13-19 2-6 19-12-15-18 8 4-19-16-11 19-5z"/><text x="48" y="57" font-size="12" text-anchor="middle">5K</text>',
'hs50':'<circle cx="48" cy="48" r="25"/><circle cx="48" cy="48" r="13"/><path d="M48 9v20M48 67v20M9 48h20M67 48h20"/><circle cx="48" cy="48" r="4" fill="#E5C978"/>',
'hs100':'<path d="M48 15c18 0 30 14 30 31S66 79 48 81 18 64 18 46s12-31 30-31z"/><circle cx="48" cy="45" r="17"/><path d="M48 28v34M31 45h34M36 33l24 24M60 33L36 57"/>',
'awp_hs':'<path d="M17 59h54l9-7-9-7H17zM29 45V35h28v10M38 35v-8h12v8M17 59l-5 7h20l5-7"/><circle cx="60" cy="52" r="4" fill="#E5C978"/>',
'deagle_hs':'<path d="M17 39h49l14 8-8 9H43l-7 12H24l5-13H17zM25 39v-9h29v9"/><circle cx="62" cy="47" r="4"/>',
'ak':'<path d="M13 43h56l13 7-13 7H13zM25 43l-8-13h12l11 13M51 57l-4 17h12l7-17M13 43v14"/><path d="M35 37h20"/>',
'm4':'<path d="M14 43h60l10 6-10 7H14zM24 43l-5-12h10l10 12M53 56l5 18H46l-5-18M67 43V31h8v12"/><circle cx="31" cy="50" r="3"/>',
'awp':'<path d="M10 45h68l10 6-10 6H10zM25 45V35h30v10M37 35V27h7v8M61 57l-5 17H44l-2-17M17 45l-6-8h12l7 8"/><path d="M45 22h-8M41 18v8"/>',
'deagle':'<path d="M15 38h51l17 9-9 10H43L35 70H23l6-13H15zM24 38v-9h28v9"/><path d="M63 47l9 0"/>',
'knife':'<path d="M18 65l13-13 8 8-13 13zM31 52L71 18l9 9-33 40zM19 64l-7 7 12 2"/>',
'double':'<path d="M14 60l21-21 10 10-21 21zM43 32l11-11 21 21-11 11z"/><path d="M31 20l8-8M65 70l8 8"/>',
'streak5':'<path d="M48 12l8 20 20-8-8 20 20 8-20 8 8 20-20-8-8 20-8-20-20 8 8-20-20-8 20-8-8-20 20 8z"/><path d="M48 30l5 12 13 1-10 8 3 13-11-7-11 7 3-13-10-8 13-1z"/>',
'ultra':'<path d="M48 13l9 19 21 3-15 15 4 22-19-10-19 10 4-22-15-15 21-3z"/><path d="M48 31v21M38 42h20"/>',
'streak10':'<path d="M48 12l27 10v24c0 18-12 31-27 40-15-9-27-22-27-40V22z"/><path d="M33 48l10 10 22-25"/><path d="M38 24l10-6 10 6"/>',
'regular':'<circle cx="48" cy="48" r="31"/><path d="M48 25v24l17 10"/><path d="M30 14l-8 8M66 14l8 8"/>',
'universal':'<circle cx="48" cy="48" r="29"/><path d="M48 19v58M19 48h58M28 28l40 40M68 28L28 68"/><circle cx="48" cy="48" r="9" fill="#E5C978"/>',
'pistols':'<path d="M14 35h32l8 7-6 8H34l-4 16H19l5-16H14zM52 30h25l8 7-6 8H68l-3 15H54l4-15H52z"/>',
'grenade':'<path d="M38 24h20v9H38zM34 33h28v37H34z"/><path d="M38 40h20M38 49h20M38 58h20"/><path d="M48 12v9M66 20l7-7"/>',
'knife25':'<path d="M14 60l10-10 14 14-10 10zM24 50l48-34 10 10-34 48z"/><path d="M17 24l10 10M13 34l10 10"/>',
'arsenal':'<circle cx="48" cy="48" r="31"/><path d="M48 17v62M17 48h62M26 26l44 44M70 26L26 70"/><circle cx="48" cy="48" r="12"/>',
'streak25':'<path d="M48 10l10 21 23 3-17 16 4 24-20-11-20 11 4-24-17-16 23-3z"/><path d="M48 29l6 12 13 2-10 9 2 13-11-6-11 6 2-13-10-9 13-2z"/>',
'hs_row10':'<circle cx="48" cy="48" r="29"/><circle cx="48" cy="48" r="17"/><path d="M48 10v17M48 69v17M10 48h17M69 48h17"/><path d="M38 48l7 7 14-16"/>',
'triple':'<circle cx="27" cy="48" r="10"/><circle cx="48" cy="48" r="10"/><circle cx="69" cy="48" r="10"/><path d="M27 33v-8M48 33v-8M69 33v-8"/>',
'flash':'<path d="M53 10L23 52h20l-5 26 31-44H48z"/><path d="M17 18l8 8M75 66l8 8"/>',
'harvest':'<path d="M48 15c-13 15-23 23-23 39a23 23 0 0046 0c0-16-10-24-23-39z"/><path d="M48 34v31M36 48h24"/>',
'phoenix':'<path d="M48 79c-22-9-30-28-20-44 4 9 10 11 13 11-2-13 5-24 17-34-2 15 4 20 12 27 13 13 6 33-22 40z"/><path d="M48 66c-9-5-10-14-4-21 2 5 5 6 8 7-1-6 2-10 6-14 0 7 8 11 5 19-2 6-8 9-15 9z"/>',
'long_road':'<circle cx="48" cy="48" r="30"/><path d="M18 48h60M48 18c-12 13-12 47 0 60M48 18c12 13 12 47 0 60"/><path d="M25 31h46M25 65h46"/>',
'stubborn':'<path d="M18 24l30 12 30-12-12 30 12 22-30-12-30 12 12-22z"/><path d="M48 36v28M34 50h28"/>',
'revenge':'<path d="M19 29h43l-8-9M62 29l-8 9M77 67H34l8 9M34 67l8-9"/><path d="M48 36l12 12-12 12-12-12z"/>',
'comeback':'<path d="M24 37a27 27 0 114 28"/><path d="M24 19v18h18"/><path d="M48 31v18l13 8"/>',
}
# Icon file names match the immutable achievement codes in v7.
for code,body in S.items():
    svg=f'''<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 96 96">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#FFF0A6"/><stop offset=".48" stop-color="#E6AD3E"/><stop offset="1" stop-color="#8F571B"/></linearGradient><linearGradient id="t" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#69F0D5"/><stop offset=".5" stop-color="#16B8AA"/><stop offset="1" stop-color="#08718B"/></linearGradient></defs>
<circle cx="48" cy="48" r="44" fill="#071A43" stroke="#E7B64A" stroke-width="4"/>
<circle cx="48" cy="48" r="38" fill="#0B3670" stroke="#F8D77C" stroke-width="1.5"/>
<circle cx="48" cy="48" r="32" fill="url(#t)" stroke="#E7B64A" stroke-width="2"/>
<circle cx="48" cy="48" r="27" fill="none" stroke="#F8D77C" stroke-width="1.5" stroke-dasharray="2 5"/>
<path d="M48 5l4 7-4 7-4-7zM48 77l4 7-4 7-4-7zM5 48l7-4 7 4-7 4zM77 48l7-4 7 4-7 4z" fill="#F5D477"/>
<g fill="none" stroke="#FFF4D1" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round">{body}</g>
<circle cx="48" cy="48" r="3" fill="#FFC83D"/>
</svg>'''
    (A/f'{code}.svg').write_text(svg,encoding='utf-8')
# Main product mark
Path('assets/app.svg').write_text('''<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
<defs><linearGradient id="lapis" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#174E91"/><stop offset=".52" stop-color="#092B62"/><stop offset="1" stop-color="#06183E"/></linearGradient><linearGradient id="gold" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#FFF0A6"/><stop offset=".48" stop-color="#E6AD3E"/><stop offset="1" stop-color="#98601E"/></linearGradient></defs>
<rect x="4" y="4" width="120" height="120" rx="18" fill="url(#lapis)" stroke="url(#gold)" stroke-width="4"/>
<path d="M16 40L38 30 64 37 90 30 112 40 96 53 64 48 32 53Z" fill="#13A99A" stroke="#F0C45B" stroke-width="2"/>
<path d="M23 77L42 61 64 68 86 61 105 77 87 91 64 84 41 91Z" fill="#0B6D78" stroke="#E7B84A" stroke-width="2"/>
<path d="M64 34C48 43 43 61 48 83L64 101 80 83C85 61 80 43 64 34Z" fill="url(#gold)" stroke="#FFF0A6" stroke-width="3"/>
<path d="M64 43V91M51 58L64 65 77 58M51 77L64 84 77 77" fill="none" stroke="#0A3760" stroke-width="3"/>
<circle cx="64" cy="64" r="5" fill="#FFF1B0"/></svg>''',encoding='utf-8')
# Decorative winged-scarab centerpiece for the dashboard hero.
Path('assets/hero.svg').write_text('''<svg xmlns="http://www.w3.org/2000/svg" width="220" height="220" viewBox="0 0 220 220">
<defs>
 <linearGradient id="gold" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#FFF0A8"/><stop offset=".48" stop-color="#E9A72B"/><stop offset="1" stop-color="#A85B19"/></linearGradient>
 <linearGradient id="wing" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#42E0C8"/><stop offset="1" stop-color="#087F83"/></linearGradient>
 <radialGradient id="sun"><stop stop-color="#FFE7A0"/><stop offset="1" stop-color="#E9A72B"/></radialGradient>
</defs>
<circle cx="110" cy="104" r="77" fill="none" stroke="#E9A72B" stroke-width="1.5" opacity=".55"/>
<circle cx="110" cy="104" r="66" fill="none" stroke="#42DCC8" stroke-width="1.2" stroke-dasharray="3 7" opacity=".7"/>
<circle cx="110" cy="62" r="27" fill="url(#sun)" stroke="#FFF0A8" stroke-width="2"/>
<path d="M110 13v13M110 98v13M61 62h13M146 62h13M76 28l9 9M135 87l9 9M144 28l-9 9M85 87l-9 9" stroke="#FFD166" stroke-width="3" stroke-linecap="round"/>
<path d="M100 104C72 73 42 78 19 108c20 2 30 12 35 25-16-2-26 5-35 17 35 12 66 3 91-25z" fill="url(#wing)" stroke="#FFD166" stroke-width="3" stroke-linejoin="round"/>
<path d="M120 104c28-31 58-26 81 4-20 2-30 12-35 25 16-2 26 5 35 17-35 12-66 3-91-25z" fill="url(#wing)" stroke="#FFD166" stroke-width="3" stroke-linejoin="round"/>
<path d="M110 91c-18 10-25 30-22 52l22 28 22-28c3-22-4-42-22-52z" fill="url(#gold)" stroke="#FFF0A8" stroke-width="3"/>
<path d="M110 100v60M94 118l16 8 16-8M92 139l18 9 18-9" fill="none" stroke="#0B5260" stroke-width="3" stroke-linecap="round"/>
<path d="M82 173l28 19 28-19M66 183l44 25 44-25" fill="none" stroke="#E9A72B" stroke-width="2" opacity=".85"/>
<circle cx="110" cy="104" r="5" fill="#FFF0A8"/>
</svg>''',encoding='utf-8')
# Original achievement-unlock cue: deep ceremonial hit, bright bronze-like chime,
# and a short airy tail. Generated locally; no external or copyrighted audio.
rate=44100
duration=1.18
frames=[]
def env(t, attack, decay):
    if t < 0: return 0.0
    if t < attack: return t / max(attack, 1e-6)
    return math.exp(-(t-attack)/max(decay, 1e-6))
for i in range(int(rate*duration)):
    t=i/rate
    # Soft low drum body with a quick transient and a rounded low resonance.
    kick_env=math.exp(-t*8.0)
    kick=(math.sin(2*math.pi*(92-26*min(t/.22,1))*t)*0.27
          + math.sin(2*math.pi*47*t)*0.10)*kick_env
    transient=math.sin(2*math.pi*145*t)*0.12*math.exp(-t*34)
    # Three inharmonic metallic partials create a bronze/temple-bell character.
    chime=0.0
    for freq,amp,decay,delay in ((784.0,.17,.72,.045),(1174.7,.105,.48,.055),
                                  (1568.0,.055,.34,.065),(2349.3,.025,.22,.07)):
        if t>=delay:
            x=t-delay
            chime += amp*math.sin(2*math.pi*freq*x)*math.exp(-x/decay)
    # Gentle airy shimmer, kept quiet so it never sounds like a harsh notification.
    shimmer=(math.sin(2*math.pi*3120*t)+.45*math.sin(2*math.pi*4180*t))
    shimmer*=.012*math.exp(-max(0,t-.08)*5.5) if t>=.08 else 0
    sample=(kick+transient+chime+shimmer)*0.78
    # Smooth final fade avoids an abrupt cutoff.
    fade=min(1.0,max(0.0,(duration-t)/.16))
    sample*=fade
    frames.append(struct.pack('<h',int(max(-1,min(1,sample))*32767)))
with wave.open('assets/sounds/unlock.wav','wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(b''.join(frames))
print('icons',len(S),'sound',duration,'s')
