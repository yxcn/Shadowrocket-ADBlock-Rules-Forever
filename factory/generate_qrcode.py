import qrcode
from publications import PROFILE, QR_CODE

BASE_URL = 'https://yxcn.github.io/Shadowrocket-ADBlock-Rules-Forever/'


def main():
    QR_CODE.parent.mkdir(exist_ok=True)
    url = BASE_URL + PROFILE.name
    image = qrcode.make(url, error_correction=qrcode.constants.ERROR_CORRECT_M)
    image.resize((100, 100)).save(QR_CODE)
    print(f'Generated: figure/{QR_CODE.name} -> {url}')


if __name__ == '__main__':
    main()
