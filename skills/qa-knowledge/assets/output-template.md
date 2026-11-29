# QA Knowledge decision / entry output

通常の回答はMarkdownです。機械validatorへ渡す必要がある場合だけ、Markdown内にJSON code blockをちょうど1つ置きます。owner routingだけなら`action: "route_to_owner"`、knowledge保存ならactionと`entry`に`assets/entry-template.md`のstructured identity、provenance、currentness dependency、適用scope、stateを含めます。createではroot listingがcompleteであることを、保存済みのcreate / update / revalidationではcurrent fileのwriteとreadbackが成功したことを記録します。replacementが途中で止まった場合は未完了stepと再開先を明示し、両entryを確認せず完了扱いしません。

```json
{
  "action": "route_to_owner | create | update | revalidation | replacement | lookup | blocked",
  "owner_skill": null,
  "entry": null,
  "currentness_status": "unresolved",
  "storage": {
    "complete_root_snapshot": false,
    "current_file_write_confirmed": false,
    "readback_matches": false,
    "replacement_steps_complete": false
  }
}
```
