from os.path import exists
from json import loads, dumps
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..client import Client


class Sessions:
    def __init__(self, client: "Client") -> None:
        self.client = client

    def check_session_exists(self) -> bool:
        return exists(f"{self.client.session}.pyrubi")

    def load_session_data(self) -> dict:
        with open(f"{self.client.session}.pyrubi", encoding="UTF-8") as file:
            return loads(file.read())

    async def create_session(self) -> dict:
        while True:
            phone_number = input("Enter the phone number » ")
            try:
                send_code_data = await self.client.send_code(phone_number=phone_number)
            except Exception:
                print("The phone number is invalid! Please try again.")
                continue

            if send_code_data["status"] == "SendPassKey":
                while True:
                    pass_key = input(f'\nEnter the pass key [{send_code_data["hint_pass_key"]}]  » ')
                    send_code_data = await self.client.send_code(phone_number=phone_number, pass_key=pass_key)
                    if send_code_data["status"] == "InvalidPassKey":
                        print(f'\nThe pass key({send_code_data["hint_pass_key"]}) is invalid! Please try again.')
                        continue
                    break

            while True:
                phone_code = input("\nEnter the code » ").strip()
                sign_in_data = await self.client.sign_in(
                    phone_number=phone_number,
                    phone_code_hash=send_code_data["phone_code_hash"],
                    phone_code=phone_code,
                )
                if sign_in_data["status"] != "OK":
                    print("The code is invalid! Please try again.")
                    continue
                break

            from ..crypto import Cryption
            session_data = {
                "auth": Cryption.decryptRsaOaep(sign_in_data["private_key"], sign_in_data["auth"]),
                "private_key": sign_in_data["private_key"],
                "user": sign_in_data["user"],
            }

            with open(f"{self.client.session}.pyrubi", "w", encoding="UTF-8") as file:
                file.write(dumps(session_data, indent=4))

            return session_data

    # Backward-compatible method names.
    cheackSessionExists = check_session_exists
    loadSessionData = load_session_data
    createSession = create_session
