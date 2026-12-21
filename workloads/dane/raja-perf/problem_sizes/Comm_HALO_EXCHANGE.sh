case "$problem_class" in
    A)
        array_size=5000000
        repfact=0.2
        ;;
    B)
        array_size=5000000
        repfact=1
        ;;
    C)
        array_size=5000000
        repfact=2
        ;;
    *)
        echo "Unknown problem class: $problem_class"
        exit 1
        ;;
esac