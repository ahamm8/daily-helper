class FakeStorage:
    def __init__(self):
        self.files = {}
        self.link_calls = 0

    def upload(self, path, data, content_type):
        self.files[path] = (data, content_type)

    def delete(self, paths):
        for path in paths:
            self.files.pop(path, None)

    def links(self, paths):
        self.link_calls += 1
        return {p: f"https://storage.test/{p}?token=abc" for p in paths if p in self.files}
