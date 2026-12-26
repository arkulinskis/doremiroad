

class BlobMedia(object):
    def __init__(self, content_type, content, name=None):
        self.content_type, self._c, self.name = content_type, content, name
        self.length = len(content)
    def get_bytes(self): return self._c
