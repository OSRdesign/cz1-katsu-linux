# CZ1: undo the forced mirror and tell applications which way each camera faces
import sys
p = sys.argv[1] + '/src/libcamera/sensor/camera_sensor_legacy.cpp'
t = open(p).read()
def sub(old, new):
    global t
    assert t.count(old) == 1, (old, t.count(old))
    t = t.replace(old, new)
sub('''static_cast<int32_t>(!!(transform & Transform::HFlip) !=
						    (model() == "ov8856"))); /* CZ1: module reads out mirrored */''',
    '''static_cast<int32_t>(!!(transform & Transform::HFlip)));''')
sub('''	} else {
		LOG(CameraSensor, Warning) << "Failed to retrieve the camera location";
	}
''', '''	} else if (model() == "ov8856" || model() == "ov02a10") {
		/* CZ1: no orientation in the device tree, rear and front sensor. */
		properties_.set(properties::Location,
				model() == "ov8856" ? properties::CameraLocationBack
						    : properties::CameraLocationFront);
	} else {
		LOG(CameraSensor, Warning) << "Failed to retrieve the camera location";
	}
''')
open(p, 'w').write(t)
print('patched')
