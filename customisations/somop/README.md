# somop configs

Put [somop](https://github.com/HDRUK/somop) YAML configs here to serve a collection from synthetic data you describe. Each `*.yaml` file is one config. A collection in `provision.json` uses it with `"somop": "<file>.yaml"` in place of `"synthetic": true`.

The stack generates the data, loads it into the synthetic Postgres and starts a BUNNY for the collection. When the file changes, it drops the collection's data and generates it again.

There's an example in [`examples/somop/`](../../examples/somop/). See [Collections](../../docs/customising/collections.md#somop-collections).
