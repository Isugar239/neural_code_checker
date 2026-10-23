from dataclasses import dataclass
from google import genai
from google.genai import types
MODE_GEMINI = "gemini"
MODE_TOKENS = "tokens"
MODE_EMBEDDINGS = "embeddings"
LANG_JAVA = 0
LANG_PY = 1
LANG_C = 2

@dataclass
class File:
    path: str
    data: str
    lang: int

config = types.GenerateContentConfig(
    system_instruction=f"Ты утилита для проверки двух кодов.\
    Тебе на вход подаются 2 разделенных кода на одном языке программирования, ты должен их проанализировать и составить отчет.\
    Отчет должен содержать: массив строк из двумерных кортежей где первому промежутку из 1 файла соотвуствует промежуток из 2 файла.\
        После этого строкой твое мнение.\
            Возвращай в формате coicidences: {[], []}, ... \n opinion: "
)
client = None

class AnalysisRequest:
    def __init__(self, filesArray, mode):
        self.files = filesArray
        self.mode = mode
        if(self.mode == MODE_GEMINI):
            global client
            try:
                client = genai.Client()
            except Exception as e:
                return(f'Cannot open chat.\n {e}')

            
    def compare(self):
        if(self.mode == MODE_GEMINI):
            otchet = client.models.generate_content(
                model='gemini-3.6-flash',
                contents=f'compare this code {self.filesArray[0].data} \n \n \n and this one {self.filesArray[1].data}',
                config = config
            )
            print(otchet.text)
        


class AnalysisResult:
    def __init__(self):
        self.score = None
        self.summary = ""
        self.matches = []


class Analyzer:
    def compare(self, request):

        pass
