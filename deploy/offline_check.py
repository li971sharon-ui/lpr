"""Run on the target CPU before offering a shortcut."""
import av, cv2, numpy, openpyxl, waitress, server, scripts_ocr, regional, vision
import onnxruntime as ort
ort.disable_telemetry_events()
for name in regional.DIGESTS:
    regional.session(name)
for name in vision.DIGESTS:
    vision._model(name)
scripts_ocr._model()
image=cv2.imread('static/car.jpg')
if image is None or not vision.detect(image,image):
    raise RuntimeError('Sample plate detection failed')
print('Platewise models and sample detection passed.')
if not vision.vehicle_boxes(image):
    raise RuntimeError('Sample vehicle verification failed')
