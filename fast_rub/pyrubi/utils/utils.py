from random import (
    choices,
    randint
)
from time import time
from re import (
    finditer,
    sub
)
from base64 import b64encode
from io import BytesIO
from tempfile import NamedTemporaryFile
try:
    from mutagen import (
        mp3,
        File
    )
except ImportError:
    mp3, File = None, None
try:
    from filetype import guess
except ImportError:
    guess = None
from os import (
    system,
    chmod,
    remove
)
from .configs import Configs
from .reacrions import REACTION_MAP
from ..exceptions import InvalidAuth, NotRegistered, InvalidInput, TooRequests



class Utils:
    @staticmethod
    def randomTmpSession() -> str:
        return "".join(choices("abcdefghijklmnopqrstuvwxyz", k=32))

    @staticmethod
    def randomDeviceHash() -> str:
        return "".join(choices("0123456789", k=26))

    @staticmethod
    def randomRnd() -> str:
        return str(randint(-99999999, 99999999))

    @staticmethod
    def privateParse(private: str) -> str | None:
        if private:
            if not private.startswith("-----BEGIN RSA PRIVATE KEY-----"):
                private = "-----BEGIN RSA PRIVATE KEY-----\n" + private

            if not private.endswith("-----END RSA PRIVATE KEY-----"):
                private += "\n-----END RSA PRIVATE KEY-----"

            return private.replace("\n", "\n").strip()

    @staticmethod
    def getState() -> int:
        return int(time()) - 150
    
    @staticmethod
    def phone_number_parser_fa_en(phone: str) -> str:
        parsed = phone.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))
        return parsed

    @staticmethod
    def phone_number_parse(phone_number: str) -> str:
        phone_number = Utils.phone_number_parser_fa_en(phone_number).strip().replace("+", "")
        if phone_number.startswith("09"):
            phone_number = f"98{phone_number[1:]}"
            return phone_number
        return phone_number

    @staticmethod
    def getChatTypeByGuid(object_guid: str) -> str:
        for chatType in [
            ("u0", "User"),
            ("g0", "Group"),
            ("c0", "Channel"),
            ("s0", "Service"),
            ("b0", "Bot")
        ]:
            if object_guid.startswith(chatType[0]):
                return chatType[1]
        return "Unknown"

    @staticmethod
    def isChatType(chatType: str) -> bool | None:
        chatType = chatType.lower()
        for type in ["user", "group", "channel", "service", "bot"]:
            if type == chatType:
                return True

    @staticmethod
    def isMessageType(messageType: str) -> bool | None:
        messageType = messageType.lower()
        for type in ["text", "image", "video", "gif", "video message", "voice", "music", "file"]:
            if type == messageType:
                return True
    
    @staticmethod
    def format_file(type_file: str | None = None) -> str | None:
        if not type_file:
            return None
        for type_,pass_ in {"File":"", "Image":".png", "Voice":".mp3", "Music":".mp3", "Gif":".mp4" , "Video":".mp4"}.items():
            if type_ == type_file:
                name_file = type_+pass_
                return name_file
        return None

    @staticmethod
    def getChatTypeByLink(link: str) -> str | None:
        if "rubika.ir/joing" in link:
            return "Group"
        elif "rubika.ir/joinc" in link:
            return "Channel"

    @staticmethod
    def checkMetadata(text) -> tuple:
        if text is None:
            return [], ""

        real_text = sub(r"``|\*\*|__|~~|--|@@|##|", "", text)
        metadata = []
        conflict = 0
        mentionObjectIndex = 0
        result = []

        patterns = {
            "Mono": r"\`\`([^``]*)\`\`",
            "Bold": r"\*\*([^**]*)\*\*",
            "Italic": r"\_\_([^__]*)\_\_",
            "Strike": r"\~\~([^~~]*)\~\~",
            "Underline": r"\-\-([^__]*)\-\-",
            "Mention": r"\@\@([^@@]*)\@\@",
            "Spoiler": r"\#\#([^##]*)\#\#",
        }

        for style, pattern in patterns.items():
            for match in finditer(pattern, text):
                metadata.append((match.start(), len(match.group(1)), style))

        metadata.sort()

        for start, length, style in metadata:
            if not style == "Mention":
                result.append({
                    "type": style,
                    "from_index": start - conflict,
                    "length": length,
                })
                conflict += 4
            else:
                mentionObjects = [i.group(1) for i in finditer(r"\@\(([^(]*)\)", text)]
                mentionType = Utils.getChatTypeByGuid(object_guid=mentionObjects[mentionObjectIndex]) or "Link"

                if mentionType == "Link":
                    result.append(
                        {
                            "from_index": start - conflict,
                            "length": length,
                            "link": {
                                "hyperlink_data": {
                                    "url": mentionObjects[mentionObjectIndex]
                                },
                                "type": "hyperlink",
                            },
                            "type": mentionType,
                        }
                    )
                else:
                    result.append(
                        {
                            "type": "MentionText",
                            "from_index": start - conflict,
                            "length": length,
                            "mention_text_object_guid": mentionObjects[mentionObjectIndex],
                            "mention_text_object_type": mentionType
                        }
                    )
                real_text = real_text.replace(f"({mentionObjects[mentionObjectIndex]})", "")
                conflict += 6 + len(mentionObjects[mentionObjectIndex])
                mentionObjectIndex += 1

        return result, real_text
    
    @staticmethod
    def checkLink(url: str) -> bool | None:
        for i in ["http:/", "https://"]:
            if url.startswith(i):
                return True

    @staticmethod
    def getMimeFromByte(data: bytes) -> str:
        if guess is None:
            raise ImportError("The filetype library is not installed! for install: 'pip install fastrub[pyrubi]'")
        mime = guess(data)
        return "pyrubi" if mime is None else mime.extension

    @staticmethod
    def generateFileName(mime: str) -> str:
        return f"Pyrubi Library {randint(1, 1000)}.{mime}"

    @staticmethod
    def getImageSize(data: bytes) -> tuple:
        try:
            from PIL import Image
        except ImportError:
            raise ImportError("Library 'pillow' is not installed. for install: 'pip install pillow' or 'pip install fastrub[pyrubi-pillow]'")
        width, height = Image.open(BytesIO(data)).size
        return width, height

    @staticmethod
    def getImageThumbnail(data: bytes) -> str:
        try:
            from PIL import Image
        except ImportError:
            raise ImportError("Library 'pillow' is not installed. for install: 'pip install pillow' or 'pip install fastrub[pyrubi-pillow]'")
        image = Image.open(BytesIO(data))
        width, height = image.size
        if height > width:
            new_height = 40
            new_width = round(new_height * width / height)
        else:
            new_width = 40
            new_height = round(new_width * height / width)
        image = image.resize((new_width, new_height), Image.LANCZOS) # pyright: ignore[reportAttributeAccessIssue]
        changed_image = BytesIO()
        image.save(changed_image, format="PNG")
        return b64encode(changed_image.getvalue()).decode("UTF-8")

    @staticmethod
    def getVideoData(data: bytes) -> tuple:
        try:
            from moviepy import VideoFileClip
            with NamedTemporaryFile(delete=False, dir=".") as temp_video:
                temp_video.write(data)
                temp_path = temp_video.name
            chmod(temp_path, 0o777)
            try:
                from PIL import Image
            except ImportError:
                raise ImportError("Library 'pillow' is not installed. for install: 'pip install pillow' or 'pip install fastrub[pyrubi-pillow]'")
            with VideoFileClip(temp_path) as clip:
                duration = clip.duration
                resolution = clip.size
                thumbnail = clip.get_frame(0)
                thumbnail_image = Image.fromarray(thumbnail) # pyright: ignore[reportArgumentType]
                thumbnail_buffer = BytesIO()
                thumbnail_image.save(thumbnail_buffer, format="JPEG")
                thumbnail_b64 = b64encode(thumbnail_buffer.getvalue()).decode("UTF-8")
                clip.close()
            remove(temp_path)
            return thumbnail_b64, resolution, duration
        except ImportError:
            print("Can't get video data! Please install the moviepy library with: 'pip install moviepy'")
            return Configs.defaultTumbInline, [900, 720], 1
        except:
            return Configs.defaultTumbInline, [900, 720], 1

    @staticmethod
    def getVoiceDuration(data: bytes) -> int:
        file = BytesIO()
        file.write(data)
        file.seek(0)
        if mp3:
            return mp3.MP3(file).info.length
        else:
            raise ImportError("Library 'mutagen' is not installed. for install: 'pip install fastrub[pyrubi]'")

    @staticmethod
    def getMusicArtist(data: bytes) -> str:
        try:
            if File:
                audio = File(BytesIO(data), easy=True)
            else:
                raise ImportError("Library 'mutagen' is not installed. for install: 'pip install fastrub[pyrubi]'")
            if audio and "artist" in audio:
                return audio["artist"][0]
            return "pyrubi"
        except Exception:
            return "pyrubi"

    @staticmethod
    def reaction_to_id(reaction: str) -> int:
        if len(reaction) != 1:
            raise ValueError("The reaction not has 1 len !")
        if not reaction in REACTION_MAP.keys():
            raise ValueError("The reaction is not valid !")
        return REACTION_MAP[reaction]
    
    @staticmethod
    def raise_error(result: dict):
        status_det = result["status_det"]
        errors = {
            "INVALID_AUTH": InvalidAuth(),
            "NOT_REGISTERED": NotRegistered(),
            "INVALID_INPUT": InvalidInput(),
            "TOO_REQUESTS": TooRequests()
        }
        error = errors[status_det]
        raise error
    
    @staticmethod
    def check_guid(guid: str) -> bool:
        st = guid.startswith(("u", "g", "c", "s", "b"))
        if st:
            if len(guid) == 32:
                for chr in guid:
                    if (chr.isascii() and (chr.isalpha() and chr.isascii() or chr.isdigit())):
                        return True
        return False

    @staticmethod
    def check_guid_raise(guid: str):
        if not Utils.check_guid(guid=guid):
            from ..exceptions import InvalidGuid
            raise InvalidGuid('Invalid Guid. The Guid must be 32 characters long and must also start with one of the letters "b", "u", "c", "g" or "s".')
    
    @staticmethod
    def check_message_id(id: str) -> bool:
        return id.isdigit() and len(id) == 19

    @staticmethod
    def check_message_id_raise(id: str):
        if not Utils.check_message_id(id=id):
            from ..exceptions import InvalidMessageId
            raise InvalidMessageId('Invalid Message Id. The Message Id be 19 characters long and must also is number: 1234567890123456789')


class Colors:
    RESET = "\033[0m"
    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"
    BG_RESET = "\033[49m"
    BG_BLACK = "\033[40m"
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"
    BG_BLUE = "\033[44m"
    BG_MAGENTA = "\033[45m"
    BG_CYAN = "\033[46m"
    BG_WHITE = "\033[47m"
