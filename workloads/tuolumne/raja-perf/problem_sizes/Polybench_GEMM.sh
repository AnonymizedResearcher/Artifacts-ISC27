case "$problem_class" in
    A) array_size=$((6 * 1000000)) ;;
    B) array_size=$((18 * 1000000)) ;;
    C) array_size=$((36 * 1000000)) ;;
    *)
        echo "Unknown problem class: $problem_class"
        exit 1
        ;;
esac