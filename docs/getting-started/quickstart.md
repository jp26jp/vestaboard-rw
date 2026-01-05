## Quickstart

### Read the current message

```python
from vestaboard import VestaboardClient

client = VestaboardClient(api_key="YOUR_READ_WRITE_API_KEY")

current = client.read_write.get_current_message()
print(current.current_message.id)
print(current.current_message.layout_as_list())
```

### Send a text message

```python
client.read_write.send_message(text="Hello World")
```

### Send a layout

The Read/Write API also supports sending a raw layout array
([docs](https://docs.vestaboard.com/docs/read-write-api/endpoints)).

```python
layout = [[0 for _ in range(22)] for _ in range(6)]
client.read_write.send_message(layout=layout)
```

