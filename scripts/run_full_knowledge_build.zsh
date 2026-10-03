#!/bin/zsh
set -u

repo_root=${0:A:h:h}
cd "$repo_root"
log_root=server/data/resources/knowledge/review/full-build-logs
mkdir -p "$log_root"

pids=()
labels=()

run_shard() {
  local label=$1
  shift
  env LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8 \
    python3 scripts/knowledge_corpus.py ocr --ocr-batch-size 4 "$@" \
    >"$log_root/$label.log" 2>&1 &
  pids+=($!)
  labels+=($label)
  print "[started] $label pid=$!"
}

run_shard xuxiu --only xuxiu_siku_1292
run_shard xiangcheng --only xiangcheng_ncl_06858,huangdi_neijing_suwen_wdl3044
run_shard remaining --only zunsheng_bajian_naxi,xiangcheng_nlc_book1,bencao_gangmu_book1_ynutcm,zhenjiu_jiayijing_vol1_2,zhenjiu_jiayijing_vol3_5

failed=0
for index in {1..${#pids}}; do
  if wait ${pids[$index]}; then
    print "[finished] ${labels[$index]}"
  else
    print "[failed] ${labels[$index]} log=$log_root/${labels[$index]}.log"
    failed=1
  fi
done

if (( failed )); then
  print "[stopped] OCR shard failure; full index was not replaced"
  exit 1
fi

env LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8 \
  python3 scripts/knowledge_corpus.py build --all \
  >"$log_root/build.log" 2>&1
print "[complete] full knowledge index rebuilt"
