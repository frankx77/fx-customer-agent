import redis

client=redis.Redis(
    host="localhost",
    port=6379,
    decode_responses=True
)

client.set(
    "name",
    "张三"
)

print(
    client.get("name")
)