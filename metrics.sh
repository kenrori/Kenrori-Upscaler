for id in anime manga jpeg;do for f in results/$id-*.png;do case $f in *-lo.png|*-hi.png)continue;;esac; echo "$f $(compare -metric PSNR results/$id-hi.png "$f" null: 2>&1)";done;done
