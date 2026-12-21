case "$problem_class" in
    A) array_size=$((4 * 100000)) ;;
    B) array_size=$((12 * 100000)) ;;
    C) array_size=$((24 * 100000)) ;;
    *)
        echo "Unknown problem class: $problem_class"
        exit 1
        ;;
esac