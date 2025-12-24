import base64
with open('3.png', 'rb') as f:
    img = open('image2.raw', 'wb')
    img.write(base64.b64encode(f.read()))
    img.close()
