import re, sys
paths = {'larb3':'/soc/larb@1a002000','larb6':'/soc/larb@1a001000','iommu':'/soc/iommu@10205000',
 'spm':'/soc/syscon@10006000/power-controller','scp':'/soc/scp@10500000','camsys':'/soc/syscon@1a000000',
 'topckgen':'/soc/syscon@10000000','pio':'/soc/pinctrl@10005000'}
for n in ('vcama1','vcama2','vcamd','vcamio','vcn18'):
    paths['mt6358_%s_reg' % n] = '/soc/pwrap@1000d000/pmic/regulators/ldo_' + n
patch = open(sys.argv[1]).read()  # Tinnci's patches/0003-...-krane-cameras.patch
def added(after, before=None):
    "added (+) lines of the hunk whose context contains `after`"
    for h in re.split(r'^@@.*$', patch, flags=re.M):
        if after in h:
            return '\n'.join(l[1:] for l in h.splitlines() if l.startswith('+') and not l.startswith('+++'))
    raise SystemExit('hunk not found: ' + after)
soc  = added('camisp: camisp@1a000000')
pins = added('camera_pins_cam0: cam0-pins')
i2c2 = added('sensor_main: sensor-main@10')
i2c4 = added('sensor_sub: sensor-sub@3d')
tail = added('&seninf {')
# this hunk starts by closing the node above it and relies on context to close its own
assert i2c4.lstrip().startswith('};')
i2c4 = i2c4.lstrip()[2:] + '\n\t};'
# extra pin groups are written against labels defined in `pins`
head = ''.join('#include <dt-bindings/%s.h>\n' % h for h in ('clock/mt8183-clk','memory/mt8183-larb-port',
  'power/mt8183-power','gpio/gpio','interrupt-controller/arm-gic','interrupt-controller/irq','pinctrl/mt8183-pinfunc'))
out = head
out += '&{/soc} {\n%s\n};\n' % soc
out += '&{/soc/pinctrl@10005000} {\n%s\n};\n' % pins
out += '&{/soc/i2c@11009000} {\n%s\n};\n' % i2c2
out += '&{/soc/i2c@11008000} {\n%s\n};\n' % i2c4
out += tail + '\n'
for k, v in paths.items():
    out = re.sub(r'&%s\b' % k, '&{%s}' % v, out)
open('cz1-camera.dtsi', 'w', newline='\n').write(out)
