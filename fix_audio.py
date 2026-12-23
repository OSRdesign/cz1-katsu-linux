import re, pathlib, shutil
p = pathlib.Path('/usr/share/alsa/ucm2/MediaTek/mt8183/mt8183_da7219_rt1015p/HiFi.conf')
bak = p.with_name(p.name + '.orig')
if not bak.exists(): shutil.copy2(p, bak)
t = bak.read_text()
routes = ['I2S3_CH1 DL1_CH1', 'I2S3_CH2 DL1_CH2', 'UL3_CH1 ADDA_UL_CH1', 'UL3_CH2 ADDA_UL_CH2']
# never disconnect the DMA routes, and connect them as soon as the use case starts
for r in routes:
    t = re.sub(r"[ \t]*cset \"name='%s' 0\"\n" % r, '', t)
on = ''.join("\t\tcset \"name='%s' 1\"\n" % r for r in routes)
if re.search(r'SectionVerb\s*\{', t) and 'EnableSequence [' in t.split('SectionDevice')[0]:
    t = t.replace('EnableSequence [\n', 'EnableSequence [\n' + on, 1)
else:
    t = 'SectionVerb {\n\tEnableSequence [\n' + on + '\t]\n}\n\n' + t
# let the sound server switch to headphones when a jack is plugged in
def values(dev, extra):
    global t
    i = t.index('SectionDevice."%s"' % dev); j = t.index('Value {\n', i) + len('Value {\n')
    t = t[:j] + extra + t[j:]
values('Speaker', '\t\tPlaybackPriority 100\n')
values('Headphones', '\t\tPlaybackPriority 200\n\t\tJackControl "Headphones Jack"\n')
values('Mic', '\t\tCapturePriority 100\n')
values('Headset', '\t\tCapturePriority 200\n\t\tJackControl "Headset Mic Jack"\n')
p.write_text(t)
