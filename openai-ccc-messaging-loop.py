import os

from openai import OpenAI
from openai.types.chat.chat_completion_message_param import ChatCompletionMessageParam

client = OpenAI(
    base_url="https://inference.hetzner.com/v1",
    api_key=os.environ.get("HETZNER_INFERENCE_TOKEN"),
)

message_history = [{"role": "system", "content": "You are a Euro-coder"}, {"role": "user", "content":"Let's learn how to code openai chat compleations style in more then one language! This way we can be multi-lingual coding the code that runs the chat were using to chat about coding!'"}]

r = client.chat.completions.create(
    model="zai-org/GLM-5.3-Flash",
    messages=message_history,
)

message_history.append(r.choices[0].message)

print(len(r.choices))
print("Here's the initial Response:")
print(r.choices[0].message.content)

print("\n-_@^&=+", '-' * 60, "+=&^@_-\n")
count_rcs = 0

"""
for choice in r.choices:
    message_history.append(choice.message)
    input("Press Enter to continue...")
    print()
    print(choice.message, "choice number:", count_rcs)
    print()
    count_rcs+=1
"""

user_input = input("Press Enter to continue...")
print("Type your response: ")
user_input = input()
while True:
    message_history.append({"role": "user", "content": user_input})
    r = client.chat.completions.create(
        model="zai-org/GLM-5.3-Flash",
        messages=message_history,
    )
    message_history.append(r.choices[0].message)
    print(r.choices[0].message.content)
    print("\n-_@^&=+", '-' * 60, "+=&^@_-\n")
    print(f"\nthere are {len(message_history)} messages so far\n")
    input("Press Enter to continue...")
    print("\nType your response: ")
    user_input = input()
    if user_input.lower() == "exit":
        break

if __name__ == "__main__":
    main()
