from pydantic import TypeAdapter

if __name__ == "__main__":
    adapter = TypeAdapter(list[int])
    result = adapter.validate_json('[1,"2",3]')
    print(result,type(result)) #[1, 2, 3] <class 'list'>
