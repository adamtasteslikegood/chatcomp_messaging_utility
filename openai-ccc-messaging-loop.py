import os
import sys
from time import sleep

from openai import OpenAI
from starlette.exceptions import HTTPException

from message_history import MessageHistory, MessageHistoryManager, fail_open_wrapper

ExceptionHandler = HTTPException(status_code=500, detail=fail_open_wrapper)

print("OpenAI CCC Messaging Loop")

CHAT_COMPLETIONS_URL = "https://inference.hetzner.com/v1"

client = OpenAI(
    base_url=CHAT_COMPLETIONS_URL,
    api_key=os.environ.get("HETZNER_INFERENCE_TOKEN"),
)

print("OpenAI Client Initialized..")

message_history: MessageHistory = MessageHistory()
manager: MessageHistoryManager = MessageHistoryManager(message_history)
manager.set_system_message("You are a helpful coding assistant, Specializing in Python. Currently, you are focused on OPENAI chat completion compatible CLI apps that interact with OPENAI-compatible APIs and other APIs, SDKs and CLI tools that also use the chat completions messages, and response object format for Posix/Linux shells: bash, zsh and fish. Fast API framework, and Markdown are also important. ")

print("System Message Set")

manager.add_message("user", "Hello. We're working on a chat completion compatible CLI app that interacts with OPENAI compatible APIs and manages the chat completions messages and message history. The next step is adding support for adding a file to the message history using the '@' symbol.")

print("User Message Added")

messages = manager.get_messages()

print("Here are the messages:")
print(messages)

print(f"Sending Request to '{CHAT_COMPLETIONS_URL}'...")

async def await_response(r: ChatCompletion):
    time_till_response: int = 0 # milliseconds
    while True:
        print(".", end="", flush=True)
        time_till_response += 100
        sleep(0.1)
        if time_till_response > (MAX_RESPONSE_TIME if MAX_RESPONSE_TIME else 360000):
            break
        if r.choices[0].message.content:
            break
    print("Response Received!!!\n")


print("Response Received\n")

manager.add_message("assistant", r.choices[0].message.content)

print("Here's the initial Response:")
print(r.choices[0].message.content)

print("\n-_@^&=+", '-' * 60, "+=&^@_-\n")
count_rcs = 0

manager.log_messages()
user_input = input("Press Enter to continue...")
print("Type your response: ")
user_input = input()
while True:
    manager.add_message("user", user_input)
    r = client.chat.completions.create(
        model="zai-org/GLM-5.3-Flash",
        messages=manager.get_messages(),
        stream=False,
    )
    manager.add_message("assistant", r.choices[0].message.content)
    last_message = manager.get_last_message()
    print(f"## {last_message['role']}\n\n{last_message['content']}\n")
    print("\n-_@^&=+", '-' * 60, "+=&^@_-\n")
    print(f"\nthere are {manager.count_messages()} messages so far\n")
    input("Press Enter to continue...")
    print("\nType your response: ")
    user_input = input()
    if user_input.lower() == "exit":
        manager.log_messages()
        file_name = input("Enter a file name to save messages [messages.json]: ")
        if not file_name:
            file_name = "messages.json"
        try:
            manager.save_messages_to_file(file_name)
        except Exception as e:  # noqa: BLE001
            print(f"Error: {e}, Traceback: {traceback.format_exc()}")
            print("Failed to save messages to file, saving to default...")
            try:
                manager.save_messages_to_file("messages.json")
            except Exception as e:  # noqa: BLE001
                print(f"Error: {e}, Traceback: {traceback.format_exc()}")
                sys.exit(1)
            else:
                print(f"Messages saved to {file_name}")
        finally:
            print("Exiting...")
            sys.exit(0)
    break
else:
    print(f"Timeout: no response from assistant.. Timeout: {timeout} seconds")


if __name__ == "__main__":
    main()
