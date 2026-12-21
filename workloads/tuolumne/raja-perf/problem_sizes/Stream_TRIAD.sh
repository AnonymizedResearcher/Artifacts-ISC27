case "$problem_class" in
    A) array_size=$((8 * 1000000)) ;;
    B) array_size=$((64 * 1000000)) ;;
    C) array_size=$((128 * 1000000)) ;;
    *)
        echo "Unknown problem class: $problem_class"
        exit 1
        ;;
esac