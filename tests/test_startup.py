import os

from langchain_ollama import ChatOllama


def test_local_inference() -> None:
    url = os.environ["OLLAMA_URL"]
    model = os.environ["OLLAMA_MODEL"]
    response = ChatOllama(
        base_url=url, model=model, reasoning=False, temperature=0,
        num_predict=64, client_kwargs={"timeout": 120},
    ).invoke("Say hello in one short sentence.").content
    assert isinstance(response, str) and response.strip(), "Ollama returned no text"
    print(f"Ollama replied: {response}")
