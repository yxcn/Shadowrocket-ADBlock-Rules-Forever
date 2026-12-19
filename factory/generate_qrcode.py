import qrcode
from publications import BASE_URL, QRS


def main():
    for path, profile in QRS.items():
        path.parent.mkdir(exist_ok=True)
        url = BASE_URL + profile.name
        image = qrcode.make(url, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=6)
        image.save(path)
        print(f'Generated: figure/{path.name} -> {url}')


if __name__ == '__main__':
    main()
