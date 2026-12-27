#include <stdio.h>

int main()
{
    int n;
    printf("Enter you number : \n");
    scanf("%d", &n);
    int reminder = n % 10;
    if (reminder % 2 == 0)
    {
        printf("enen\n");
    }
    else
        printf("odd\n");

    return 0;
}