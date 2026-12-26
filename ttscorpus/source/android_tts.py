from urllib.parse import urljoin


class AndroidTTS:
    def __init__(self, server_address):
        self.server_address = server_address.rstrip("/") + "/"

    def __call__(self, text, outfile, lang='en_US'):
        import requests

        data = {'phrase': text, 'language': lang}
        response = requests.get(urljoin(self.server_address, 'tts.wav'), params=data, timeout=60)
        response.raise_for_status()
        with open(f'{outfile}.wav', "wb") as f_out:
            f_out.write(response.content)
