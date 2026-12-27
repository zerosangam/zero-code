#include <stdio.h>

int main()
{
    int P, R;
    printf("Enter first : \n");
    scanf("%d", &P);
    printf("Enter second : \n");
    scanf("%d", &R);

    printf("B %d\n", P);
    printf("B %d\n", R);

    int temp = P;
    P = R;
    R = temp;
    printf("A %d\n", P);
    printf("A %d\n", R);

    return 0;
}